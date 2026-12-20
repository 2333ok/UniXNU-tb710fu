/* The last BHIE entry contains DMA descriptors, not firmware data. */
static bool lapis_read_dump(const struct image_info *img, size_t off,
			    void *dst, size_t len)
{
	u8 *out = dst;
	u32 i;

	for (i = 0; i + 1 < img->entries; i++) {
		const struct mhi_buf *b = &img->mhi_buf[i];
		size_t n;

		if (off >= b->len) {
			off -= b->len;
			continue;
		}
		n = min_t(size_t, len, b->len - off);
		memcpy(out, (const u8 *)b->buf + off, n);
		len -= n;
		if (!len)
			return true;
		out += n;
		off = 0;
	}
	return false;
}

/* Read only the subsystem failure reason from the firmware file table. */
static int lapis_sfr(const struct image_info *img, char *reason, size_t cap)
{
	u8 header[8], entry[64];
	u32 pos, end, i;
	size_t offset, total = 0;

	for (i = 0; i + 1 < img->entries; i++)
		total += img->mhi_buf[i].len;
	if (!lapis_read_dump(img, 0, header, sizeof(header)))
		return -EINVAL;
	end = get_unaligned_le32(header + 4);
	if (end < 72 || end > total || (end - 8) % 64)
		return -EINVAL;
	offset = end;
	for (pos = 8; pos < end; pos += 64) {
		u64 bytes;

		if (!lapis_read_dump(img, pos, entry, sizeof(entry)))
			return -EINVAL;
		bytes = get_unaligned_le64(entry + 16);
		if (bytes > total - offset)
			return -EINVAL;
		for (i = 44; i + 2 < 64 && entry[i]; i++) {
			size_t n, j;
			if ((entry[i] | 32) != 's' || (entry[i+1] | 32) != 'f' ||
			    (entry[i+2] | 32) != 'r')
				continue;
			n = min_t(size_t, bytes, cap - 1);
			if (!n || !lapis_read_dump(img, offset, reason, n))
				return -ENODATA;
			for (j = 0; j < n && reason[j] >= ' ' && reason[j] <= '~'; j++)
				;
			reason[j] = 0;
			return j ? 0 : -ENODATA;
		}
		offset += bytes;
	}
	return -ENOENT;
}
