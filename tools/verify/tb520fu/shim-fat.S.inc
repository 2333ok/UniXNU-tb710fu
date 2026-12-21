  /* x0 is ABL's live FDT. The rest of the shim needs x1 unchanged.
     The complete input must be in RAM_Low1, below ABL_Inputs.
     Reject unexpected layouts before making the extra copy. */
  ldr   x11, =0xb7025000
  cmp   x0, x11
  b.ne  _FirmwareOnly
  ldr   x11, =0xa8000000
  cmp   x1, x11
  b.lo  _FirmwareOnly
  ldr   x11, =(0xb7000000 - FD_SIZE)
  cmp   x1, x11
  b.hi  _FirmwareOnly
  add   x4, x1, #0x300, lsl #12
  ldr   x5, =0xb9000000
  ldr   x6, =0xbe000000
_FatCopy:
  ldp   x2, x3, [x4], #16
  stp   x2, x3, [x5], #16
  cmp   x5, x6
  b.lo  _FatCopy
  dsb   sy
  mrs   x9, ctr_el0
  ubfx  x9, x9, #16, #4
  mov   x10, #4
  lsl   x9, x10, x9
  ldr   x8, =0xb9000000
_FatClean:
  dc    cvac, x8
  add   x8, x8, x9
  cmp   x8, x6
  b.lo  _FatClean
  dsb   sy
_FirmwareOnly:
