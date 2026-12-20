/** @file
  Interactive UniXNU Tools plugin: TB520FU System, Memory, Storage (UFS/GPT) & Protocol Diagnostics.

  Inspect uses read-only probes. USB status refreshes while the page is open.
  - Graphics Output Protocol & Ramoops persistent_ram (0xA2000000) status
  - GCD Memory Space Map (SystemMemory / Reserved / MMIO checks for UFS, USB, FDT)
  - Protocol presence (UniXNULoader, SimpleFS, BlockIo, USB, Fastboot)
  - Full read-only GPT validation & partition/slot_active dump across every UFS BlockIo LUN

  SPDX-License-Identifier: BSD-2-Clause-Patent
**/

#include <PiDxe.h>
#include <Uefi.h>
#include <Library/BaseLib.h>
#include <Library/BaseMemoryLib.h>
#include <Library/DebugLib.h>
#include <Library/DxeServicesTableLib.h>
#include <Library/MemoryAllocationLib.h>
#include <Library/PcdLib.h>
#include <Library/PrintLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiRuntimeServicesTableLib.h>
#include <Library/UefiLib.h>
#include <Protocol/BlockIo.h>
#include <Protocol/PartitionInfo.h>
#include <Protocol/DiskIo.h>
#include <Protocol/SimpleFileSystem.h>
#include <Protocol/SimpleTextIn.h>
#include <Protocol/UniXNULoader.h>
#include <Protocol/UniXNUMenuPlugin.h>
#include <Protocol/AcpiTable.h>
#include <Protocol/Rng.h>
#include <Protocol/Smbios.h>
#include <Protocol/Usb2HostController.h>
#include <Protocol/UsbIo.h>
#include <Library/IoLib.h>
#define TB520FU_SPMI_READ32(Address)         MmioRead32 ((UINTN)(Address))
#define TB520FU_SPMI_WRITE32(Address, Value) MmioWrite32 ((UINTN)(Address), (Value))
#define TB520FU_SPMI_BARRIER()               MemoryFence ()
#include "../Tb520fuKeyInputDxe/Tb520fuSpmiKeys.h"
#include "Tb520fuDiagFont.h"
#include "../../Include/Tb520fuGpt.h"
#include "../Tb520fuRamoopsDxe/Ramoops.h"

#define RAMOOPS_PHYSICAL_BASE  0xA2000000U
#define MAX_DIAG_LINES         512U
#define MAX_LINE_CHARS         120U
#define ROW_GAP_PX             4U
#define PAD_X_PX               32U
#define PAD_Y_PX               16U

typedef enum {
  DiagColorNormal = 0,
  DiagColorHeader,
  DiagColorOk,
  DiagColorWarn,
  DiagColorError,
  DiagColorDim
} DIAG_COLOR_KIND;

typedef struct {
  DIAG_COLOR_KIND  Kind;
  CHAR8            Text[MAX_LINE_CHARS + 1];
} DIAG_LINE;

typedef struct {
  DIAG_LINE  *Lines;
  UINTN      Count;
  BOOLEAN    Truncated;
} DIAG_REPORT;

STATIC CONST EFI_GRAPHICS_OUTPUT_BLT_PIXEL  mBgColor     = { 0x0F, 0x0C, 0x0B, 0 };
STATIC CONST EFI_GRAPHICS_OUTPUT_BLT_PIXEL  mColorNormal = { 0xF5, 0xF3, 0xF2, 0 };
STATIC CONST EFI_GRAPHICS_OUTPUT_BLT_PIXEL  mColorHeader = { 0xFA, 0xA5, 0x60, 0 };
STATIC CONST EFI_GRAPHICS_OUTPUT_BLT_PIXEL  mColorOk     = { 0x80, 0xDE, 0x4A, 0 };
STATIC CONST EFI_GRAPHICS_OUTPUT_BLT_PIXEL  mColorWarn   = { 0x15, 0xCC, 0xFA, 0 };
STATIC CONST EFI_GRAPHICS_OUTPUT_BLT_PIXEL  mColorError  = { 0x80, 0x8A, 0xFF, 0 };
STATIC CONST EFI_GRAPHICS_OUTPUT_BLT_PIXEL  mColorDim    = { 0x8D, 0x83, 0x7C, 0 };

STATIC CONST EFI_GRAPHICS_OUTPUT_BLT_PIXEL *
ColorForKind (
  IN DIAG_COLOR_KIND  Kind
  )
{
  switch (Kind) {
    case DiagColorHeader: return &mColorHeader;
    case DiagColorOk:     return &mColorOk;
    case DiagColorWarn:   return &mColorWarn;
    case DiagColorError:  return &mColorError;
    case DiagColorDim:    return &mColorDim;
    default:              return &mColorNormal;
  }
}

STATIC
VOID
AddLine (
  IN OUT DIAG_REPORT      *Report,
  IN     DIAG_COLOR_KIND  Kind,
  IN     CONST CHAR8      *Format,
  ...
  )
{
  VA_LIST  Args;
  if (Report->Lines == NULL) {
    return;
  }
  if (Report->Count >= MAX_DIAG_LINES) {
    Report->Truncated = TRUE;
    return;
  }
  Report->Lines[Report->Count].Kind = Kind;
  VA_START (Args, Format);
  AsciiVSPrint (Report->Lines[Report->Count].Text, MAX_LINE_CHARS + 1, Format, Args);
  VA_END (Args);
  Report->Count++;
}

STATIC
UINTN
CountProtocolHandles (
  IN EFI_GUID  *Guid
  )
{
  EFI_STATUS  Status;
  EFI_HANDLE  *Handles = NULL;
  UINTN       Count = 0;

  Status = gBS->LocateHandleBuffer (ByProtocol, Guid, NULL, &Count, &Handles);
  if (Handles != NULL) {
    FreePool (Handles);
  }
  return EFI_ERROR (Status) ? 0 : Count;
}

STATIC
VOID
ProbeGcdMemory (
  IN OUT DIAG_REPORT  *Report
  )
{
  EFI_STATUS                       Status;
  UINTN                            NumDesc = 0;
  EFI_GCD_MEMORY_SPACE_DESCRIPTOR  *Map = NULL;
  UINT64                           SysBytes = 0;
  UINT64                           ResBytes = 0;
  UINTN                            SysCount = 0;
  UINTN                            ResCount = 0;
  UINTN                            MmioCount = 0;
  BOOLEAN                          UfsMapped = FALSE;
  BOOLEAN                          UsbMapped = FALSE;
  BOOLEAN                          FdtMapped = FALSE;
  BOOLEAN                          HighRamMapped = FALSE;
  UINT64                           MaxRamEnd = 0;

  AddLine (Report, DiagColorHeader, "[Memory Map (GCD)]");
  Status = gDS->GetMemorySpaceMap (&NumDesc, &Map);
  if (EFI_ERROR (Status) || Map == NULL) {
    AddLine (Report, DiagColorError, "  GetMemorySpaceMap failed: %r", Status);
    return;
  }

  for (UINTN i = 0; i < NumDesc; i++) {
    UINT64  Base = Map[i].BaseAddress;
    UINT64  End  = Base + Map[i].Length;

    if (Map[i].GcdMemoryType == EfiGcdMemoryTypeSystemMemory) {
      SysCount++;
      SysBytes += Map[i].Length;
      if (Base <= 0xB7025000ULL && End >= 0xB7FFFFFFULL) {
        FdtMapped = TRUE;
      }
      if (Base >= 0x800000000ULL) {
        HighRamMapped = TRUE;
      }
      if (End > MaxRamEnd) {
        MaxRamEnd = End;
      }
    } else if (Map[i].GcdMemoryType == EfiGcdMemoryTypeReserved) {
      ResCount++;
      ResBytes += Map[i].Length;
    } else if (Map[i].GcdMemoryType == EfiGcdMemoryTypeMemoryMappedIo) {
      MmioCount++;
      if (Base <= 0x01D84000ULL && End >= 0x01D87000ULL) {
        UfsMapped = TRUE;
      }
      if (Base <= 0x0A600000ULL && End >= 0x0A610000ULL) {
        UsbMapped = TRUE;
      }
    }
  }

  FreePool (Map);

  AddLine (Report, DiagColorNormal,
           "  SystemRAM: %Lu MiB (%u desc, top=0x%Lx) | Reserved: %Lu MiB (%u) | MMIO: %u",
           SysBytes >> 20, (UINT32)SysCount, MaxRamEnd,
           ResBytes >> 20, (UINT32)ResCount, (UINT32)MmioCount);
  AddLine (Report, (FdtMapped && HighRamMapped) ? DiagColorOk : DiagColorWarn,
           "  Checks: FDT/Initrd(0xB7025000)=%a | HighBank(>32G)=%a | USB(0x0A600000)=%a",
           FdtMapped ? "OK" : "MISSING",
           HighRamMapped ? "OK" : "NO",
           UsbMapped ? "MMIO" : "NO");
  AddLine (Report, UfsMapped ? DiagColorOk : DiagColorWarn,
           "  UFS_MMIO(0x01D84000): %a (expected in static map if HWIO does not add)",
           UfsMapped ? "MAPPED" : "NOT IN STATIC GCD");
}

STATIC
VOID
ProbeRamoops (
  IN OUT DIAG_REPORT  *Report
  )
{
  CONST TR_BYTE  *Zone = (CONST TR_BYTE *)(UINTN)RAMOOPS_PHYSICAL_BASE;
  TR_VIEW        View0;
  TR_VIEW        View16;
  UINT32         Sig;
  BOOLEAN        Ok0;
  BOOLEAN        Ok16;

  AddLine (Report, DiagColorHeader, "[Ramoops Persistent Console @ 0x%08x]", RAMOOPS_PHYSICAL_BASE);
  Sig  = TrLe32 (Zone);
  Ok0  = TrParse (Zone, TR_ZONE_BYTES, 0, &View0) != 0;
  Ok16 = TrParse (Zone, TR_ZONE_BYTES, 16, &View16) != 0;

  if (Ok0 || Ok16) {
    AddLine (Report, DiagColorOk,
             "  DBGC valid: sig=0x%08x ECC0=%a(sz=%u) ECC16=%a(sz=%u)",
             Sig,
             Ok0 ? "OK" : "NO", Ok0 ? View0.Size : 0U,
             Ok16 ? "OK" : "NO", Ok16 ? View16.Size : 0U);
  } else {
    AddLine (Report, DiagColorDim,
             "  No retained kernel console (sig=0x%08x, start=0x%08x, size=0x%08x)",
             Sig, TrLe32 (Zone + 4), TrLe32 (Zone + 8));
  }
}

// Protocols installed by the stock TB520FU PIL, GLINK and PMIC GLINK drivers.
// Presence alone does not imply that the remote ADSP endpoint is running.
STATIC EFI_GUID mIpccGuid = {
  0x52858ad7, 0x8b16, 0x4137, {0x9c, 0x64, 0xdf, 0xe0, 0x4d, 0x94, 0x2e, 0x80}
};
// FULL_ADSP ProxyGuid in stock uefipil.cfg and services referenced by PILProxyDxe.
STATIC EFI_GUID mAdspProxyGuid = {
  0x36fe27e1, 0x33e9, 0x45ad, {0x98, 0xda, 0xc8, 0x84, 0x38, 0xca, 0x88, 0x16}
};
STATIC EFI_GUID mQcomDtbGuid = {
  0x0389b776, 0x625f, 0x11eb, {0x83, 0xbe, 0xc7, 0x41, 0xa9, 0x13, 0xde, 0x34}
};
STATIC EFI_GUID mNpaGuid = {
  0x79d6c870, 0x725e, 0x489e, {0xa0, 0xa1, 0x27, 0xe7, 0xa5, 0xd0, 0xcb, 0x35}
};
STATIC EFI_GUID mSsrGuid = {
  0x3966ae2d, 0x2972, 0x4560, {0xba, 0xfb, 0x1a, 0x9d, 0x5e, 0xe7, 0xe6, 0xe0}
};
STATIC EFI_GUID mPilGuid = {
  0x1f4f1da3, 0x4d8d, 0x4894, {0xba, 0x2a, 0x13, 0xd3, 0x20, 0x7f, 0x97, 0x39}
};
STATIC EFI_GUID mGlinkGuid = {
  0x3bfcf64d, 0x00cd, 0x41cb, {0xbe, 0xa5, 0xa7, 0x6c, 0x3a, 0x24, 0x3d, 0xed}
};
STATIC EFI_GUID mPmicGlinkGuid = {
  0x7429eb07, 0xf2e3, 0x4a6b, {0xaa, 0x96, 0xc9, 0x09, 0xcd, 0x95, 0x6e, 0xf7}
};

STATIC
EFI_STATUS
ReadMdt (
  IN EFI_FILE_PROTOCOL *Root,
  IN CHAR16 *Path,
  OUT UINT32 *Crc
  )
{
  EFI_FILE_PROTOCOL *File = NULL;
  UINTN Size = 65537;
  UINT8 *Data;
  EFI_STATUS Status = Root->Open (Root, &File, Path, EFI_FILE_MODE_READ, 0);
  if (EFI_ERROR (Status)) {
    return Status;
  }
  Data = AllocatePool (Size);
  if (Data == NULL) {
    File->Close (File);
    return EFI_OUT_OF_RESOURCES;
  }
  Status = File->Read (File, &Size, Data);
  File->Close (File);
  if (!EFI_ERROR (Status)) {
    if (Size > 65536 || Size < 52 || CompareMem (Data, "\x7f" "ELF\x01\x01", 6) != 0) {
      Status = EFI_UNSUPPORTED;
    } else {
      *Crc = TbGptCrc32 (Data, Size);
    }
  }
  FreePool (Data);
  return Status;
}

// TB520FU EnvDxeEnhanced publishes the Qualcomm DT interface. Mirror only
// the read operations used by native PILProxyDxe at 1ca8, 1ce4 and 1d20.
// No This argument. Node storage is opaque and owned by this call.
typedef struct {
  UINT64 Reserved0[6];
  INT32 (EFIAPI *FindNode)(VOID *, CONST CHAR8 *);
  UINT64 Reserved1[11];
  INT32 (EFIAPI *GetSize)(VOID *, CONST CHAR8 *, UINT32 *);
  INT32 (EFIAPI *ReadBytes)(VOID *, CONST CHAR8 *, CHAR8 *, UINT32);
  INT32 (EFIAPI *ReadU32)(VOID *, CONST CHAR8 *, UINT32 *);
  INT32 (EFIAPI *ReadCells)(VOID *, CONST CHAR8 *, UINT32 *, UINT32);
} TB_QCOM_DT;

STATIC_ASSERT (OFFSET_OF (TB_QCOM_DT, FindNode) == 0x30, "DT node offset");
STATIC_ASSERT (OFFSET_OF (TB_QCOM_DT, GetSize) == 0x90, "DT length offset");
STATIC_ASSERT (OFFSET_OF (TB_QCOM_DT, ReadU32) == 0xa0, "DT integer offset");

STATIC_ASSERT (OFFSET_OF (TB_QCOM_DT, ReadBytes) == 0x98, "DT bytes offset");
STATIC_ASSERT (OFFSET_OF (TB_QCOM_DT, ReadCells) == 0xa8, "DT cells offset");

// The native proxy consumes NUL-separated names and one UINT32 per rail.
// Limit each read to the observed DT size. Never issue an NPA vote.
STATIC
VOID
ProbeRailNames (
  DIAG_REPORT *Report, TB_QCOM_DT *Dt, UINT64 *Node, UINT32 Rails, UINT32 Levels
  )
{
  CHAR8 Names[64] = {0};
  CHAR8 Icb[32] = {0};
  UINT32 Votes[8] = {0};
  UINT32 IcbSize = 0;
  UINT32 Count = 0;
  INT32 Rc;

  if (Dt->ReadBytes == NULL || Dt->ReadCells == NULL ||
      Rails == 0 || Rails > sizeof (Names) ||
      Levels == 0 || Levels > sizeof (Votes) || Levels % sizeof (UINT32) != 0) {
    AddLine (Report, DiagColorWarn, "  ADSP: unsupported rail data");
    return;
  }
  Rc = Dt->ReadBytes (Node, "rail_names", Names, Rails);
  if (Rc != 0 || Names[Rails - 1] != 0) {
    AddLine (Report, DiagColorWarn, "  ADSP: invalid rail_names rc=%d", Rc);
    return;
  }
  for (UINT32 i = 0; i < Rails; ++i) {
    if (Names[i] == 0) {
      ++Count;
      if (i + 1 < Rails) {
        Names[i] = ',';
      }
    } else if (Names[i] < 0x20 || Names[i] > 0x7e) {
      Names[i] = '?';
    }
  }
  if (Count != Levels / sizeof (UINT32)) {
    AddLine (Report, DiagColorWarn, "  ADSP: rail count mismatch %u (%a)", Count, Names);
    return;
  }
  Rc = Dt->ReadCells (Node, "rail_voltage_levels", Votes, Levels);
  if (Rc == 0 && Count == 2) {
    AddLine (Report, DiagColorHeader, "  ADSP rails: %a | levels=0x%x,0x%x", Names, Votes[0], Votes[1]);
  } else {
    AddLine (Report, DiagColorWarn, "  ADSP rails: %a | count=%u rc=%d", Names, Count, Rc);
  }
  Rc = Dt->GetSize (Node, "icb_name", &IcbSize);
  if (Rc == 0 && IcbSize > 0 && IcbSize < sizeof (Icb)) {
    Rc = Dt->ReadBytes (Node, "icb_name", Icb, IcbSize);
    for (UINT32 i = 0; i < IcbSize && Icb[i] != 0; ++i) {
      if (Icb[i] < 0x20 || Icb[i] > 0x7e) {
        Icb[i] = '?';
      }
    }
  }
  AddLine (Report, DiagColorHeader, "  ADSP icb_name=%a bytes=%u rc=%d",
           (Rc == 0 && Icb[0] != 0) ? Icb : "-", IcbSize, Rc);
}

// Native TB520FU NpaDxe 0x10003: +0x70 -> 0x15b0 -> 0x9500.
// Lookup only. The wrapper returns EFI_SUCCESS and stores 0 (found)
// or 2 (not found) separately. No clients, votes or callbacks.
typedef struct {
  UINT64 Revision;
  UINT64 Reserved[13];
  EFI_STATUS (EFIAPI *Available)(CONST CHAR8 *, UINT32 *);
} TB_NPA;
STATIC_ASSERT (OFFSET_OF (TB_NPA, Available) == 0x70, "NPA availability offset");

STATIC
VOID
ProbeAdspResources (DIAG_REPORT *Report)
{
  TB_NPA *Npa = NULL;
  // pil_proxy_vote_1 in stock xbl_config_b. CX is a separate control.
  STATIC CONST CHAR8 *Names[] = {
    "/vcs/vdd_lpi_mx", "/vcs/vdd_lpi_cx", "/icb/arbiter", "/vcs/vdd_cx"
  };
  UINT32 Result[ARRAY_SIZE (Names)];

  if (CountProtocolHandles (&mNpaGuid) != 1 ||
      EFI_ERROR (gBS->LocateProtocol (&mNpaGuid, NULL, (VOID **)&Npa)) ||
      Npa == NULL || Npa->Revision != 0x10003 || Npa->Available == NULL) {
    AddLine (Report, DiagColorWarn, "  NPA: no matching availability interface");
    return;
  }
  for (UINTN i = 0; i < ARRAY_SIZE (Names); ++i) {
    Result[i] = MAX_UINT32;
    if (EFI_ERROR (Npa->Available (Names[i], &Result[i]))) {
      AddLine (Report, DiagColorWarn, "  NPA: lookup failed %a", Names[i]);
      return;
    }
  }
  AddLine (Report, DiagColorHeader,
           "  NPA: LPI_MX=%u LPI_CX=%u ICB=%u CX=%u (0=found 2=missing)",
           Result[0], Result[1], Result[2], Result[3]);
}

STATIC
VOID
ProbeProxyConfig (IN OUT DIAG_REPORT *Report)
{
  TB_QCOM_DT *Dt = NULL;
  UINT64 Node[8] = {0};
  UINT32 Id = 0;
  UINT32 Client = 0;
  UINT32 Rails = 0;
  UINT32 Levels = 0;
  INT32 Rc;
  INT32 ClientRc;
  INT32 RailsRc;
  INT32 LevelsRc;

  if (CountProtocolHandles (&mAdspProxyGuid) != 1 ||
      CountProtocolHandles (&mQcomDtbGuid) != 1) {
    return;
  }
  if (EFI_ERROR (gBS->LocateProtocol (&mQcomDtbGuid, NULL, (VOID **)&Dt)) ||
      Dt == NULL || Dt->FindNode == NULL || Dt->ReadU32 == NULL || Dt->GetSize == NULL) {
    AddLine (Report, DiagColorWarn, "  ADSP DT: no reader");
    return;
  }
  Rc = Dt->FindNode (Node, "/soc/pil/pil_proxy_vote/pil_proxy_vote_1");
  if (Rc != 0) {
    AddLine (Report, DiagColorWarn, "  ADSP DT: pil_proxy_vote_1 lookup rc=%d", Rc);
    return;
  }
  Rc = Dt->ReadU32 (Node, "subsys_id", &Id);
  if (Rc != 0 || Id != 1) {
    AddLine (Report, DiagColorWarn, "  ADSP DT: subsys_id=%u rc=%d", Id, Rc);
    return;
  }
  ClientRc = Dt->GetSize (Node, "client_name", &Client);
  RailsRc = Dt->GetSize (Node, "rail_names", &Rails);
  LevelsRc = Dt->GetSize (Node, "rail_voltage_levels", &Levels);
  AddLine (Report, (ClientRc || RailsRc || LevelsRc) ? DiagColorWarn : DiagColorHeader,
           "  ADSP DT: id=1 client=%u rails=%u levels=%u bytes | rc=%d/%d/%d",
           Client, Rails, Levels, ClientRc, RailsRc, LevelsRc);
  if (RailsRc == 0 && LevelsRc == 0) {
    ProbeRailNames (Report, Dt, Node, Rails, Levels);
  }
}

STATIC
VOID
ProbeAdsp (IN OUT DIAG_REPORT *Report)
{
  EFI_HANDLE *Handles = NULL;
  UINTN Count = 0;
  UINTN Found = 0;
  EFI_STATUS Status;

  EFI_GUID InfoGuid = { 0x882f8c2b, 0x9646, 0x435f, { 0x8d, 0xe5, 0xf2, 0x08, 0xff, 0x80, 0xc1, 0xbd } };
  UINTN InfoSize = 0;
  // PartiGuid shared by FULL_ADSP and FULL_ADSP_DTB in stock uefipil.cfg.
  EFI_GUID PilType = { 0xebd0a0a2, 0xb9e5, 0x4433, {0x87, 0xc0, 0x68, 0xb6, 0xb7, 0x26, 0x99, 0xc7} };

  AddLine (Report, DiagColorHeader, "  Protocols: IPCC=%u PIL=%u Glink=%u PmicGlink=%u | MDT CRC32 (read only)",
           (UINT32)CountProtocolHandles (&mIpccGuid),
           (UINT32)CountProtocolHandles (&mPilGuid), (UINT32)CountProtocolHandles (&mGlinkGuid),
           (UINT32)CountProtocolHandles (&mPmicGlinkGuid));
  AddLine (Report, DiagColorHeader, "  FULL_ADSP: Proxy=%u QcomDtb=%u Npa=%u Ssr=%u (handles only)",
           (UINT32)CountProtocolHandles (&mAdspProxyGuid), (UINT32)CountProtocolHandles (&mQcomDtbGuid),
           (UINT32)CountProtocolHandles (&mNpaGuid), (UINT32)CountProtocolHandles (&mSsrGuid));
  ProbeProxyConfig (Report);
  // Query the variable size only. Never read or follow the firmware pointer.
  Status = gRT->GetVariable (L"ImageLoadInfoTableAddr", &InfoGuid, NULL, &InfoSize, NULL);
  if (Status == EFI_BUFFER_TOO_SMALL && InfoSize == sizeof (UINT64)) {
    AddLine (Report, DiagColorHeader, "  PIL: ImageLoadInfoTableAddr present (8 bytes, size only)");
  } else {
    AddLine (Report, DiagColorHeader, "  PIL: ImageLoadInfoTableAddr %r (size=%u)", Status, (UINT32)InfoSize);
  }
  Status = gBS->LocateHandleBuffer (ByProtocol, &gEfiPartitionInfoProtocolGuid, NULL, &Count, &Handles);
  if (EFI_ERROR (Status)) {
    AddLine (Report, DiagColorWarn, "  PartitionInfo: %r", Status);
    return;
  }
  for (UINTN i = 0; i < Count && Found < 2; ++i) {
    EFI_PARTITION_INFO_PROTOCOL *Info = NULL;
    EFI_SIMPLE_FILE_SYSTEM_PROTOCOL *Fs = NULL;
    EFI_FILE_PROTOCOL *Root = NULL;
    CHAR16 Name[37] = {0};
    UINT32 Adsp = 0;
    UINT32 Dtb = 0;
    EFI_STATUS DtbStatus;

    if (EFI_ERROR (gBS->HandleProtocol (Handles[i], &gEfiPartitionInfoProtocolGuid, (VOID **)&Info)) ||
        Info == NULL || Info->Type != PARTITION_TYPE_GPT) {
      continue;
    }
    CopyMem (Name, Info->Info.Gpt.PartitionName, sizeof (Info->Info.Gpt.PartitionName));
    if (StrCmp (Name, L"modem_a") != 0 && StrCmp (Name, L"modem_b") != 0) {
      continue;
    }
    ++Found;
    Status = gBS->HandleProtocol (Handles[i], &gEfiSimpleFileSystemProtocolGuid, (VOID **)&Fs);
    if (!EFI_ERROR (Status)) {
      Status = Fs->OpenVolume (Fs, &Root);
    }
    if (EFI_ERROR (Status)) {
      AddLine (Report, DiagColorWarn, "  modem_%c: filesystem %r", Name[6], Status);
      continue;
    }
    Status = ReadMdt (Root, L"\\image\\adsp.mdt", &Adsp);
    DtbStatus = ReadMdt (Root, L"\\image\\adsp_dtb.mdt", &Dtb);
    Root->Close (Root);
    AddLine (Report, EFI_ERROR (Status) || EFI_ERROR (DtbStatus) ? DiagColorWarn : DiagColorOk,
             "  modem_%c: adsp=%08x (%r) adsp_dtb=%08x (%r) PILtype=%u",
             Name[6], Adsp, Status, Dtb, DtbStatus,
             (UINT32)CompareGuid (&Info->Info.Gpt.PartitionTypeGUID, &PilType));
  }
  FreePool (Handles);
  if (Found == 0) {
    AddLine (Report, DiagColorWarn, "  No modem_a/b GPT handles among %u partitions", (UINT32)Count);
  }
}

// PM8550B SID 7, SCHG base 0x2500 + Type-C offset 0x600.
// Compare with Android regmap 0-07. Only issue observer reads, never PMIC writes.
STATIC
VOID
ProbeCc (
  IN OUT DIAG_REPORT *Report
  )
{
  STATIC CONST struct sk_arbiter Bus = {
    (volatile UINT32 *)0x0C400000UL, (volatile UINT32 *)0x0C440000UL,
    (volatile UINT32 *)0x0C42D000UL, 0
  };
  STATIC int Apid = -1;
  STATIC UINT32 Owner;
  STATIC UINT32 FaultMap;
  STATIC UINT32 FaultOwner;
  STATIC BOOLEAN FaultValid;
  STATIC CONST UINT8 Reg[] = {4, 5, 6, 7, 8, 9, 10, 11, 0x44, 0x46, 0x4a};
  UINT8 Value[sizeof (Reg)];
  int Rc = 0;
  if (Apid < 0) {
    Rc = sk_find_apid (&Bus, 0x72b, &Apid);
    if (Rc == 0) {
      // Read only the v7 mapping and ownership tables. Never touch the
      // transaction window at 0x0C77F008 that faulted in stock WriteLong.
      UINT32 Count;
      CONST UINT32 FaultApid = 0x27f;
      Owner = TB520FU_SPMI_READ32 (Bus.cnfg + Apid) & 7U;
      FaultValid = sk_layout (&Bus, &Count) == 0 && FaultApid < Count;
      if (FaultValid) {
        FaultMap = TB520FU_SPMI_READ32 (Bus.core + SK_APID_MAP / 4 + FaultApid);
        FaultOwner = TB520FU_SPMI_READ32 (Bus.cnfg + FaultApid) & 7U;
      }
    }
  }
  for (UINTN i = 0; i < sizeof (Reg); ++i) {
    if (Rc == 0) {
      EFI_TPL Old = gBS->RaiseTPL (TPL_NOTIFY);
      Rc = sk_read8 (&Bus, Apid, Reg[i], &Value[i]);
      gBS->RestoreTPL (Old);
    }
    if (Rc != 0) {
      AddLine (Report, DiagColorDim, "  SPMI mapping unavailable");
      AddLine (Report, DiagColorWarn, "  PM8550B 2B%02x observer error %d APID=%d", Reg[i], Rc, Apid);
      return;
    }
    if (i == 1 && (Value[0] != 2 || Value[1] != 0xae)) {
      AddLine (Report, DiagColorDim, "  SPMI mapping unavailable");
      AddLine (Report, DiagColorWarn, "  PM8550B unexpected Type-C ID %02x/%02x", Value[0], Value[1]);
      return;
    }
  }
  if (FaultValid) {
    AddLine (Report, DiagColorDim, "  SPMI 27F map=%08x PPID=%03x owner=%u | observer only",
             FaultMap, (FaultMap >> 8) & 0xfff, FaultOwner);
  } else {
    AddLine (Report, DiagColorDim, "  SPMI 27F outside map | observer only");
  }
  AddLine (Report, DiagColorHeader,
           "  PM8550B 2B06..0B: %02x %02x %02x %02x %02x %02x | 44=%02x 46=%02x 4A=%02x | APID=%x EE=%u owner=%u",
           Value[2], Value[3], Value[4], Value[5], Value[6], Value[7], Value[8], Value[9], Value[10],
           (UINT32)Apid, (UINT32)Bus.ee, Owner);
}

// TB520FU stock UsbPwrCtrlDxe 1.3. The port query takes no This argument.
// UsbConfigDxe calls slot +0x30 with port 0 and reads DataRole at +8.
typedef struct {
  UINT64 Revision;
  UINT64 Reserved[5];
  EFI_STATUS (EFIAPI *GetPortStatus)(UINT8 Port, VOID *Buffer);
} TB_USB_POWER;

STATIC EFI_GUID mUsbPowerGuid = {
  0xe07df17e, 0xe79e, 0x4150, {0x93, 0x78, 0x50, 0x62, 0x3a, 0x14, 0x99, 0x4a}
};

STATIC
VOID
UpdateUsb (
  IN OUT DIAG_REPORT *Report,
  IN OUT CONST CHAR8 **Last,
  IN OUT CONST CHAR8 **Previous,
  IN UINT32 Tick
  )
{
  TB_USB_POWER *Power = NULL;
  UINT32 Port[16] = {0};
  CONST CHAR8 *Role = "ERROR";
  EFI_STATUS Status = gBS->LocateProtocol (&mUsbPowerGuid, NULL, (VOID **)&Power);
  if (!EFI_ERROR (Status)) {
    if (Power == NULL || Power->Revision != 0x10003 || Power->GetPortStatus == NULL) {
      Status = EFI_UNSUPPORTED;
    } else {
      Status = Power->GetPortStatus (0, Port);
    }
  }
  if (!EFI_ERROR (Status)) {
    Role = !(Port[0] & 0xff) ? "OPEN" :
           Port[2] == 1 ? "UFP" : Port[2] == 2 ? "DFP" : "UNKNOWN";
  }
  if (AsciiStrCmp (*Last, Role) != 0) {
    *Previous = *Last;
    *Last = Role;
  }
  AddLine (Report, EFI_ERROR (Status) ? DiagColorWarn : DiagColorHeader,
           "  Type-C #%u: %a -> %a | PwrCtrl=%r | attach=%u role=%u raw=%x/%x/%x/%x",
           Tick, *Previous, Role, Status, Port[0] & 0xff, Port[2], Port[1], Port[3], Port[4], Port[5]);
  if (Power != NULL && Power->Revision == 0x10003) {
    ProbeCc (Report);
  } else {
    AddLine (Report, DiagColorDim, "  SPMI mapping inactive");
    AddLine (Report, DiagColorDim, "  PM8550B observer inactive");
  }
  AddLine (Report, DiagColorOk, "  USB #%u: Usb2Hc=%u UsbIo=%u SimpleTextIn=%u BlockIo=%u | Reopen for disk list & IDs",
           Tick, (UINT32)CountProtocolHandles (&gEfiUsb2HcProtocolGuid),
           (UINT32)CountProtocolHandles (&gEfiUsbIoProtocolGuid),
           (UINT32)CountProtocolHandles (&gEfiSimpleTextInProtocolGuid),
           (UINT32)CountProtocolHandles (&gEfiBlockIoProtocolGuid));
}

STATIC
VOID
ProbeProtocols (
  IN OUT DIAG_REPORT  *Report
  )
{
  UINTN  Loader     = CountProtocolHandles (&gUniXNULoaderProtocolGuid);
  UINTN  Fs         = CountProtocolHandles (&gEfiSimpleFileSystemProtocolGuid);
  UINTN  ConIn      = CountProtocolHandles (&gEfiSimpleTextInProtocolGuid);
  UINTN  UsbIo      = CountProtocolHandles (&gEfiUsbIoProtocolGuid);
  UINTN  RngCount   = CountProtocolHandles (&gEfiRngProtocolGuid);
  UINTN  AcpiCount  = CountProtocolHandles (&gEfiAcpiTableProtocolGuid);
  UINTN  SmbiosCnt  = CountProtocolHandles (&gEfiSmbiosProtocolGuid);
  UINTN  QcomFn     = CountProtocolHandles (&gEfiUsbfnIoProtocolGuid);
  UINTN  QcomUsbDev = CountProtocolHandles (&gEfiUsbDeviceProtocolGuid);
  UINTN  EdkUsbDev  = CountProtocolHandles (&gUsbDeviceProtocolGuid);
  UINTN  FbPlat     = CountProtocolHandles (&gAndroidFastbootPlatformProtocolGuid);
  UINTN  FbTrans    = CountProtocolHandles (&gAndroidFastbootTransportProtocolGuid);

  AddLine (Report, DiagColorHeader, "[UEFI snapshot at entry]");
  AddLine (Report, Loader ? DiagColorOk : DiagColorWarn,
           "  UniXNULoader=%u | SimpleFS=%u | SimpleTextIn=%u",
           (UINT32)Loader, (UINT32)Fs, (UINT32)ConIn);
  if (RngCount > 0) {
    EFI_RNG_PROTOCOL  *Rng = NULL;
    UINT64            Sample = 0;
    EFI_STATUS        RngSt = gBS->LocateProtocol (&gEfiRngProtocolGuid, NULL, (VOID **)&Rng);
    if (!EFI_ERROR (RngSt) && Rng != NULL) {
      RngSt = Rng->GetRNG (Rng, NULL, sizeof (Sample), (UINT8 *)&Sample);
    }
    AddLine (Report, !EFI_ERROR (RngSt) ? DiagColorOk : DiagColorWarn,
             "  Platform: Rng=%u (sample=0x%016Lx %r) | AcpiTbl=%u | Smbios=%u",
             (UINT32)RngCount, Sample, RngSt, (UINT32)AcpiCount, (UINT32)SmbiosCnt);
  } else {
    AddLine (Report, DiagColorDim,
             "  Platform: Rng=%u | AcpiTbl=%u | Smbios=%u",
             (UINT32)RngCount, (UINT32)AcpiCount, (UINT32)SmbiosCnt);
  }
  if (UsbIo > 0) {
    EFI_HANDLE  *UsbHandles = NULL;
    UINTN       UsbNum = 0;
    if (!EFI_ERROR (gBS->LocateHandleBuffer (ByProtocol, &gEfiUsbIoProtocolGuid, NULL, &UsbNum, &UsbHandles)) && UsbHandles != NULL) {
      for (UINTN u = 0; u < UsbNum && u < 6; u++) {
        EFI_USB_IO_PROTOCOL        *Io = NULL;
        EFI_USB_DEVICE_DESCRIPTOR  DevDesc;
        if (!EFI_ERROR (gBS->HandleProtocol (UsbHandles[u], &gEfiUsbIoProtocolGuid, (VOID **)&Io)) &&
            Io != NULL && !EFI_ERROR (Io->UsbGetDeviceDescriptor (Io, &DevDesc))) {
          AddLine (Report, DiagColorOk,
                   "  USB[%u]: VID=0x%04x PID=0x%04x Class=0x%02x/0x%02x",
                   (UINT32)u, DevDesc.IdVendor, DevDesc.IdProduct, DevDesc.DeviceClass, DevDesc.DeviceSubClass);
        }
      }
      FreePool (UsbHandles);
    }
  }
  AddLine (Report, (EdkUsbDev && FbTrans) ? DiagColorOk : DiagColorDim,
           "  USB Dev: QcomUsbfn=%u QcomUsbDev=%u Edk2UsbDev=%u | Fastboot: Plat=%u Trans=%u",
           (UINT32)QcomFn, (UINT32)QcomUsbDev, (UINT32)EdkUsbDev, (UINT32)FbPlat, (UINT32)FbTrans);
}

STATIC
BOOLEAN
IsHighlightName (
  IN CONST CHAR8  *Name
  )
{
  return AsciiStrCmp (Name, "userdata") == 0 ||
         AsciiStrCmp (Name, "super") == 0 ||
         AsciiStrCmp (Name, "misc") == 0 ||
         AsciiStrnCmp (Name, "boot_", 5) == 0 ||
         AsciiStrnCmp (Name, "vendor_boot_", 12) == 0 ||
         AsciiStrnCmp (Name, "init_boot_", 10) == 0 ||
         AsciiStrnCmp (Name, "recovery_", 9) == 0 ||
         AsciiStrnCmp (Name, "dtbo_", 5) == 0 ||
         AsciiStrnCmp (Name, "vbmeta", 6) == 0 ||
         AsciiStrnCmp (Name, "uefi_", 5) == 0 ||
         AsciiStrnCmp (Name, "xbl_", 4) == 0;
}

STATIC
VOID
ProbeStorageAndGpt (
  IN OUT DIAG_REPORT  *Report,
  OUT    UINTN        *OutPhysicalDisks,
  OUT    UINTN        *OutValidGptDisks
  )
{
  EFI_STATUS  Status;
  EFI_HANDLE  *Handles = NULL;
  UINTN       HandleCount = 0;
  UINTN       Physical = 0;
  UINTN       Logical = 0;
  UINTN       ValidGpt = 0;
  UINT8       HeaderBuf[TB_GPT_HEADER_MAX_SIZE];

  *OutPhysicalDisks = 0;
  *OutValidGptDisks = 0;

  Status = gBS->LocateHandleBuffer (ByProtocol, &gEfiBlockIoProtocolGuid, NULL, &HandleCount, &Handles);
  if (EFI_ERROR (Status) || HandleCount == 0) {
    AddLine (Report, DiagColorWarn, "[Storage / BlockIo & UFS]");
    AddLine (Report, DiagColorWarn,
             "  No BlockIo handles (%r) -> UFS DXE not loaded or did not publish BlockIo", Status);
    if (Handles != NULL) {
      FreePool (Handles);
    }
    return;
  }

  for (UINTN i = 0; i < HandleCount; i++) {
    EFI_BLOCK_IO_PROTOCOL  *Bio;
    if (!EFI_ERROR (gBS->HandleProtocol (Handles[i], &gEfiBlockIoProtocolGuid, (VOID **)&Bio)) &&
        Bio->Media != NULL) {
      if (Bio->Media->LogicalPartition) {
        Logical++;
      } else {
        Physical++;
      }
    }
  }

  AddLine (Report, Physical ? DiagColorHeader : DiagColorWarn,
           "[Storage / BlockIo & UFS] Total=%u | PhysicalDisks=%u | Partitions=%u",
           (UINT32)HandleCount, (UINT32)Physical, (UINT32)Logical);

  UINTN  DiskIdx = 0;
  for (UINTN i = 0; i < HandleCount; i++) {
    EFI_BLOCK_IO_PROTOCOL  *Bio;
    EFI_DISK_IO_PROTOCOL   *Dio;
    TB_GPT_META            Meta;
    UINT64                 Bytes;
    UINT8                  *Entries = NULL;
    UINTN                  EntriesSize;
    UINTN                  NonEmpty = 0;
    UINTN                  Listed = 0;
    EFI_STATUS             GptSt;

    if (EFI_ERROR (gBS->HandleProtocol (Handles[i], &gEfiBlockIoProtocolGuid, (VOID **)&Bio)) ||
        Bio->Media == NULL || Bio->Media->LogicalPartition) {
      continue;
    }

    Bytes = MultU64x32 (Bio->Media->LastBlock + 1ULL, Bio->Media->BlockSize);
    AddLine (Report, DiagColorOk,
             "  Disk[%u]: Id=%u BlkSz=%u LastLba=%Lu (%Lu MiB) Present=%u RO=%u Rem=%u",
             (UINT32)DiskIdx, Bio->Media->MediaId, Bio->Media->BlockSize,
             Bio->Media->LastBlock, Bytes >> 20,
             Bio->Media->MediaPresent ? 1U : 0U,
             Bio->Media->ReadOnly ? 1U : 0U,
             Bio->Media->RemovableMedia ? 1U : 0U);
    DiskIdx++;

    if (!Bio->Media->MediaPresent || Bio->Media->BlockSize < 512U) {
      continue;
    }
    if (EFI_ERROR (gBS->HandleProtocol (Handles[i], &gEfiDiskIoProtocolGuid, (VOID **)&Dio))) {
      AddLine (Report, DiagColorWarn, "    No DiskIo protocol on handle");
      continue;
    }

    GptSt = Dio->ReadDisk (Dio, Bio->Media->MediaId, Bio->Media->BlockSize,
                           sizeof (HeaderBuf), HeaderBuf);
    if (EFI_ERROR (GptSt)) {
      AddLine (Report, DiagColorError, "    ReadDisk LBA 1 failed: %r", GptSt);
      continue;
    }
    if (!TbGptParseHeader (HeaderBuf, sizeof (HeaderBuf), Bio->Media->BlockSize, &Meta)) {
      AddLine (Report, DiagColorDim, "    No valid primary GPT at LBA 1");
      continue;
    }

    EntriesSize = (UINTN)Meta.NumberOfPartitionEntries * (UINTN)Meta.SizeOfPartitionEntry;
    Entries = AllocatePool (EntriesSize);
    if (Entries == NULL) {
      AddLine (Report, DiagColorError, "    OOM reading %u bytes of GPT entries", (UINT32)EntriesSize);
      continue;
    }

    GptSt = Dio->ReadDisk (Dio, Bio->Media->MediaId,
                           MultU64x32 (Meta.PartitionEntryLba, Bio->Media->BlockSize),
                           EntriesSize, Entries);
    if (EFI_ERROR (GptSt)) {
      AddLine (Report, DiagColorError, "    ReadDisk entries failed: %r", GptSt);
      FreePool (Entries);
      continue;
    }

    if (!TbGptVerifyEntriesCrc (Entries, &Meta)) {
      AddLine (Report, DiagColorError, "    GPT header valid, Entries CRC32 mismatch");
      FreePool (Entries);
      continue;
    }

    ValidGpt++;
    for (UINT32 j = 0; j < Meta.NumberOfPartitionEntries; j++) {
      if (!TbGptEntryIsEmpty (Entries + (UINTN)j * Meta.SizeOfPartitionEntry)) {
        NonEmpty++;
      }
    }

    AddLine (Report, DiagColorOk,
             "    GPT OK: %u non-empty / %u slots (Usable LBA %Lu..%Lu)",
             (UINT32)NonEmpty, Meta.NumberOfPartitionEntries,
             Meta.FirstUsableLba, Meta.LastUsableLba);

    for (UINT32 j = 0; j < Meta.NumberOfPartitionEntries; j++) {
      UINT8     *E = Entries + (UINTN)j * Meta.SizeOfPartitionEntry;
      uint16_t  WName[37];
      CHAR8     AName[40];
      UINT64    FirstLba;
      UINT64    LastLba;
      UINT64    Attrs;
      UINT64    PartMiB;
      BOOLEAN   Switchable;
      BOOLEAN   Active;

      if (TbGptEntryIsEmpty (E)) {
        continue;
      }

      TbGptReadEntryName (E, WName);
      for (UINTN k = 0; k < 36; k++) {
        if (WName[k] == 0) {
          AName[k] = '\0';
          break;
        }
        AName[k] = (WName[k] >= 32 && WName[k] <= 126) ? (CHAR8)WName[k] : '?';
      }
      AName[36] = '\0';

      FirstLba   = TbGptReadLe64 (E + 32);
      LastLba    = TbGptReadLe64 (E + 40);
      Attrs      = TbGptReadLe64 (E + 48);
      PartMiB    = MultU64x32 ((LastLba >= FirstLba) ? (LastLba - FirstLba + 1ULL) : 0ULL,
                               Bio->Media->BlockSize) >> 20;
      Switchable = TbGptIsSwitchableName (WName) != 0;
      Active     = (Attrs & TB_AB_ATTR_SLOT_ACTIVE) != 0ULL;

      if (!IsHighlightName (AName) && Listed >= 12 && NonEmpty > 20) {
        continue;
      }
      Listed++;
      AddLine (Report,
               (Switchable && Active) ? DiagColorOk : (Switchable ? DiagColorNormal : DiagColorDim),
               "      [%2u] %-16a LBA %8Lu..%-8Lu (%5Lu MiB) %a",
               j + 1U, AName, FirstLba, LastLba, PartMiB,
               (Switchable && Active) ? "[ACTIVE]" : (Active ? "[bit0]" : ""));
    }

    FreePool (Entries);
  }

  FreePool (Handles);
  *OutPhysicalDisks = Physical;
  *OutValidGptDisks = ValidGpt;
}

STATIC
VOID
DrawAsciiString (
  IN OUT EFI_GRAPHICS_OUTPUT_BLT_PIXEL  *BackBuffer,
  IN     UINT32                         BufWidth,
  IN     UINT32                         BufHeight,
  IN     UINT32                         X,
  IN     UINT32                         Y,
  IN     UINT32                         Scale,
  IN     EFI_GRAPHICS_OUTPUT_BLT_PIXEL  Fg,
  IN     CONST CHAR8                    *Text,
  IN     UINTN                          MaxChars
  )
{
  UINT32  Cw = TB_DIAG_GLYPH_WIDTH * Scale;
  UINT32  Ch = TB_DIAG_GLYPH_HEIGHT * Scale;

  if (Y + Ch > BufHeight) {
    return;
  }

  for (UINTN idx = 0; Text[idx] != '\0' && idx < MaxChars; idx++) {
    UINT32  Gx = X + (UINT32)idx * Cw;
    UINT8   ChCode;
    CONST UINT8 *Glyph;

    if (Gx + Cw > BufWidth) {
      break;
    }
    ChCode = (UINT8)Text[idx];
    Glyph  = mTbDiagGlyphs[(ChCode >= 0x20 && ChCode <= 0x7E) ? (ChCode - 0x20) : ('?' - 0x20)];

    for (UINT32 Row = 0; Row < TB_DIAG_GLYPH_HEIGHT; Row++) {
      for (UINT32 Col = 0; Col < TB_DIAG_GLYPH_WIDTH; Col++) {
        if ((Glyph[Row] & (0x80U >> Col)) == 0U) {
          continue;
        }
        UINT32  Py = Y + Row * Scale;
        UINT32  Px = Gx + Col * Scale;
        for (UINT32 Sy = 0; Sy < Scale; Sy++) {
          for (UINT32 Sx = 0; Sx < Scale; Sx++) {
            BackBuffer[(Py + Sy) * BufWidth + (Px + Sx)] = Fg;
          }
        }
      }
    }
  }
}

STATIC
VOID
RenderPage (
  IN EFI_GRAPHICS_OUTPUT_PROTOCOL    *Gop,
  IN CONST UNIXNU_PLUGIN_RECT        *Content,
  IN EFI_GRAPHICS_OUTPUT_BLT_PIXEL   *BackBuffer,
  IN CONST DIAG_REPORT               *Report,
  IN UINTN                           Page,
  IN UINTN                           PageCount,
  IN UINTN                           RowsPerPage,
  IN UINT32                          Scale,
  IN UINTN                           MaxCols,
  IN UNIXNU_MENU_PLUGIN_PROTOCOL     *This,
  IN UNIXNU_MENU_PLUGIN_DRAW_STATUS  DrawStatus,
  IN UINTN                           PhysDisks,
  IN UINTN                           GptDisks
  )
{
  UINTN   TotalPixels = (UINTN)Content->Width * Content->Height;
  UINT32  RowHeight   = (TB_DIAG_GLYPH_HEIGHT + ROW_GAP_PX) * Scale;
  UINTN   StartLine   = Page * RowsPerPage;
  CHAR16  StatusLine[120];

  for (UINTN i = 0; i < TotalPixels; i++) {
    BackBuffer[i] = mBgColor;
  }

  for (UINTN r = 0; r < RowsPerPage && (StartLine + r) < Report->Count; r++) {
    CONST DIAG_LINE *Line = &Report->Lines[StartLine + r];
    DrawAsciiString (
      BackBuffer,
      Content->Width,
      Content->Height,
      PAD_X_PX,
      PAD_Y_PX + (UINT32)r * RowHeight,
      Scale,
      *ColorForKind (Line->Kind),
      Line->Text,
      MaxCols
      );
  }

  Gop->Blt (Gop, BackBuffer, EfiBltBufferToVideo, 0, 0,
            Content->X, Content->Y, Content->Width, Content->Height, 0);

  if (DrawStatus != NULL) {
    UnicodeSPrint (
      StatusLine,
      sizeof (StatusLine),
      L"Diag %u/%u | Disks:%u GPT:%u%s | Vol +/- page, Power back",
      (UINT32)(Page + 1U),
      (UINT32)PageCount,
      (UINT32)PhysDisks,
      (UINT32)GptDisks,
      Report->Truncated ? L" [TRUNC]" : L""
      );
    DrawStatus (This, 0, StatusLine);
  }
}


STATIC
EFI_STATUS
EFIAPI
RunDiagnostics (
  IN UNIXNU_MENU_PLUGIN_PROTOCOL     *This,
  IN EFI_GRAPHICS_OUTPUT_PROTOCOL    *Gop,
  IN CONST UNIXNU_PLUGIN_RECT        *Content,
  IN UNIXNU_MENU_PLUGIN_DRAW_STATUS  DrawStatus
  )
{
  DIAG_REPORT                    Report;
  EFI_GRAPHICS_OUTPUT_BLT_PIXEL  *BackBuffer;
  UINT32                         Scale;
  UINT32                         RowHeight;
  UINTN                          MaxCols;
  UINTN                          RowsPerPage;
  UINTN                          Page = 0;
  UINTN                          PageCount;
  UINTN                          PhysDisks = 0;
  UINTN                          GptDisks = 0;
  EFI_INPUT_KEY                  Key;
  UINTN                          EventIndex;
  EFI_EVENT                      Events[2];
  UINTN                          EventCount = 1;
  UINTN                          UsbLine;
  UINT32                         Tick = 0;
  CONST CHAR8                    *Last = "-";
  CONST CHAR8                    *Previous = "-";

  if (Gop == NULL || Content == NULL || Content->Width == 0 || Content->Height == 0) {
    return EFI_INVALID_PARAMETER;
  }

  ZeroMem (&Report, sizeof (Report));
  Report.Lines = AllocateZeroPool (MAX_DIAG_LINES * sizeof (DIAG_LINE));
  if (Report.Lines == NULL) {
    return EFI_OUT_OF_RESOURCES;
  }

  BackBuffer = AllocatePool ((UINTN)Content->Width * Content->Height * sizeof (*BackBuffer));
  if (BackBuffer == NULL) {
    FreePool (Report.Lines);
    return EFI_OUT_OF_RESOURCES;
  }

  AddLine (&Report, DiagColorHeader, "[NPA-02] UEFI System, Memory & Storage Diagnostics (%a)",
           (CONST CHAR8 *)FixedPcdGetPtr (PcdUniXNUDeviceModel));
  if (Gop->Mode != NULL && Gop->Mode->Info != NULL) {
    AddLine (&Report, DiagColorOk,
             "  GOP: %ux%u pitch=%u fmt=%d FB=0x%Lx size=0x%Lx",
             Gop->Mode->Info->HorizontalResolution,
             Gop->Mode->Info->VerticalResolution,
             Gop->Mode->Info->PixelsPerScanLine,
             (INT32)Gop->Mode->Info->PixelFormat,
             Gop->Mode->FrameBufferBase,
             (UINT64)Gop->Mode->FrameBufferSize);
  }

  // Always reserve a visible result before the live USB rows, even if DT lookup fails.
  if (CountProtocolHandles (&mAdspProxyGuid) == 1) {
    ProbeAdspResources (&Report);
  } else {
    AddLine (&Report, DiagColorWarn, "  NPA: skipped (expected one ADSP proxy)");
  }
  UsbLine = Report.Count;
  UpdateUsb (&Report, &Last, &Previous, Tick);
  ProbeAdsp (&Report);
  ProbeRamoops (&Report);
  ProbeGcdMemory (&Report);
  ProbeProtocols (&Report);
  ProbeStorageAndGpt (&Report, &PhysDisks, &GptDisks);

  Scale       = (Content->Width >= 1800 && Content->Height >= 700) ? 2U : 1U;
  RowHeight   = (TB_DIAG_GLYPH_HEIGHT + ROW_GAP_PX) * Scale;
  RowsPerPage = (Content->Height > 2 * PAD_Y_PX) ? ((Content->Height - 2 * PAD_Y_PX) / RowHeight) : 1U;
  if (RowsPerPage == 0) {
    RowsPerPage = 1U;
  }
  MaxCols = (Content->Width > 2 * PAD_X_PX) ? ((Content->Width - 2 * PAD_X_PX) / (TB_DIAG_GLYPH_WIDTH * Scale)) : 20U;
  if (MaxCols > MAX_LINE_CHARS) {
    MaxCols = MAX_LINE_CHARS;
  }
  PageCount = (Report.Count + RowsPerPage - 1U) / RowsPerPage;
  if (PageCount == 0) {
    PageCount = 1U;
  }

  RenderPage (Gop, Content, BackBuffer, &Report, Page, PageCount,
              RowsPerPage, Scale, MaxCols, This, DrawStatus, PhysDisks, GptDisks);

  if (gST->ConIn == NULL) {
    gBS->Stall (5000000);
  } else {
    Events[0] = gST->ConIn->WaitForKey;
    if (!EFI_ERROR (gBS->CreateEvent (EVT_TIMER, TPL_APPLICATION, NULL, NULL, &Events[1]))) {
      if (!EFI_ERROR (gBS->SetTimer (Events[1], TimerPeriodic, 10000000))) {
        EventCount = 2;
      } else {
        gBS->CloseEvent (Events[1]);
      }
    }
    for ( ; ;) {
      if (EFI_ERROR (gBS->WaitForEvent (EventCount, Events, &EventIndex))) {
        break;
      }
      if (EventIndex == 1) {
        // Replace only the four reserved rows. Keep the GPT snapshot and pagination.
        DIAG_REPORT Live = Report;
        Live.Count = UsbLine;
        UpdateUsb (&Live, &Last, &Previous, ++Tick);
        if (Page <= (UsbLine + 3) / RowsPerPage) {
          RenderPage (Gop, Content, BackBuffer, &Report, Page, PageCount,
                      RowsPerPage, Scale, MaxCols, This, DrawStatus, PhysDisks, GptDisks);
        }
        continue;
      }
      if (EFI_ERROR (gST->ConIn->ReadKeyStroke (gST->ConIn, &Key))) {
        continue;
      }
      if (Key.UnicodeChar == CHAR_CARRIAGE_RETURN ||
          Key.UnicodeChar == CHAR_LINEFEED ||
          Key.ScanCode == SCAN_ESC) {
        break;
      }
      if (Key.ScanCode == SCAN_UP || Key.UnicodeChar == L'k') {
        Page = (Page > 0) ? (Page - 1U) : (PageCount - 1U);
        RenderPage (Gop, Content, BackBuffer, &Report, Page, PageCount,
                    RowsPerPage, Scale, MaxCols, This, DrawStatus, PhysDisks, GptDisks);
      } else if (Key.ScanCode == SCAN_DOWN || Key.UnicodeChar == L'j') {
        Page = (Page + 1U) % PageCount;
        RenderPage (Gop, Content, BackBuffer, &Report, Page, PageCount,
                    RowsPerPage, Scale, MaxCols, This, DrawStatus, PhysDisks, GptDisks);
      }
    }
    if (EventCount == 2) {
      gBS->CloseEvent (Events[1]);
    }
  }

  FreePool (BackBuffer);
  FreePool (Report.Lines);
  return EFI_SUCCESS;
}


STATIC UNIXNU_MENU_PLUGIN_PROTOCOL  mDiagPlugin = {
  UNIXNU_MENU_PLUGIN_PROTOCOL_SIGNATURE,
  UNIXNU_MENU_PLUGIN_PROTOCOL_VERSION,
  L"NPA-02 Inspect UFS & GPT",
  RunDiagnostics
};

EFI_STATUS
EFIAPI
Tb520fuDiagEntry (
  IN EFI_HANDLE        ImageHandle,
  IN EFI_SYSTEM_TABLE  *SystemTable
  )
{
  EFI_HANDLE  PluginHandle = NULL;
  (VOID)ImageHandle;
  (VOID)SystemTable;

  return gBS->InstallProtocolInterface (
                &PluginHandle,
                &gUniXNUMenuPluginProtocolGuid,
                EFI_NATIVE_INTERFACE,
                &mDiagPlugin
                );
}
