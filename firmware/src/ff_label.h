// What the bench burned into this chip's user block (EFUSE_BLK3): the serial
// and password on the kit's printed label (W-1259). The password locks the
// Featherframe-Setup network (W-1261).
//
// The layout is firmware/tools/bench/labels.py's (pack_block): byte 0 is 1,
// bytes 1-16 the serial padded with zeros, 17-24 the password, the rest zeros.
// Plain C++ with nothing of the ESP's in it, so server/tests/test_kit_labels.py
// compiles it and holds it to the Python that writes the block.
#pragma once
#include <stdint.h>
#include <string.h>

static const int FF_LABEL_BLOCK = 32;

struct FfLabel {
  char serial[17];
  char password[9];
};

// 1: a label, in `out`. 0: a blank block. -1: something else is burned there.
static inline int ffLabelParse(const uint8_t b[FF_LABEL_BLOCK], FfLabel* out) {
  memset(out, 0, sizeof(*out));
  bool any = false;
  for (int i = 0; i < FF_LABEL_BLOCK; i++) any = any || b[i];
  if (!any) return 0;
  if (b[0] != 1) return -1;
  int n = 0;
  while (n < 16 && b[1 + n]) n++;
  if (n == 0) return -1;
  for (int i = 0; i < 16; i++) {
    const uint8_t c = b[1 + i];
    if (i < n ? (c < 0x21 || c > 0x7e) : c != 0) return -1;
  }
  for (int i = 0; i < 8; i++) {
    const uint8_t c = b[17 + i];
    if (!c || !strchr("abcdefghjkmnpqrstuvwxyz23456789", c)) return -1;
  }
  for (int i = 25; i < FF_LABEL_BLOCK; i++) if (b[i]) return -1;
  memcpy(out->serial, b + 1, n);
  memcpy(out->password, b + 17, 8);
  return 1;
}
