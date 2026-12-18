/* Restore the 16-byte JPEG XR header omitted from a DOOM 2016 virtual texture plane.
 * vmtr.py provides the header fields and calls hdp_decode for each plane.
 * The bundled JPEG XR implementation and its license are in idjxr/.
 */
#include <stdlib.h>
#include <string.h>
#include "windowsmediaphoto.h"
#include "strcodec.h"

#define EXPORT __declspec(dllexport)

typedef struct hdp_hdr {
    int subversion;   /* 0, 1 (new scaling soft tiles) or 9 (hard tiles) */
    int overlap;      /* 0, 1, 2 */
    int rbswap;       /* image-header red/blue swap flag */
    int alpha;        /* interleaved alpha plane present */
    int cf;           /* source colour format (7 = CF_RGB) */
    int bd;           /* source bit depth (1 = BD_8) */
    int trimflex;     /* trim flexbits flag */
} hdp_hdr;

static void put_bits(unsigned char *b, int *pos, unsigned v, int n)
{
    int i;
    for (i = n - 1; i >= 0; --i) {
        if ((v >> i) & 1) b[*pos >> 3] |= (unsigned char)(0x80 >> (*pos & 7));
        ++*pos;
    }
}

/* 16 bytes: signature plus the image header for a w x h short-header spatial image. */
static void make_header(unsigned char *h, const hdp_hdr *p, int w, int hgt)
{
    int pos = 64;
    memset(h, 0, 16);
    memcpy(h, "WMPHOTO", 8);
    put_bits(h, &pos, 1, 4);                 /* codec version */
    put_bits(h, &pos, (unsigned)p->subversion, 4);
    put_bits(h, &pos, 0, 1);                 /* tiling */
    put_bits(h, &pos, 0, 1);                 /* spatial */
    put_bits(h, &pos, 0, 3);                 /* orientation */
    put_bits(h, &pos, 0, 1);                 /* index table */
    put_bits(h, &pos, (unsigned)p->overlap, 2);
    put_bits(h, &pos, 1, 1);                 /* short header */
    put_bits(h, &pos, 1, 1);                 /* long word */
    put_bits(h, &pos, 0, 1);                 /* windowing */
    put_bits(h, &pos, (unsigned)p->trimflex, 1);
    put_bits(h, &pos, 0, 1);                 /* tile stretch */
    put_bits(h, &pos, (unsigned)p->rbswap, 1);
    put_bits(h, &pos, 0, 1);                 /* reserved */
    put_bits(h, &pos, (unsigned)p->alpha, 1);
    put_bits(h, &pos, (unsigned)p->cf, 4);
    put_bits(h, &pos, (unsigned)p->bd, 4);
    put_bits(h, &pos, (unsigned)(w - 1), 16);
    put_bits(h, &pos, (unsigned)(hgt - 1), 16);
}

/* Decode one plane stream into w x h x 4 bytes (bRGB selects R,G,B,A rather than B,G,R,A order).
 * Returns 0 on success. */
EXPORT int hdp_decode(const unsigned char *stream, int len, const hdp_hdr *p, int w, int h, int bRGB,
                      unsigned char *out)
{
    CWMImageInfo ii;
    CWMIStrCodecParam scp;
    CWMImageBufferInfo bi;
    CTXSTRCODEC ctx = NULL;
    struct WMPStream *ws = NULL;
    unsigned char *buf;
    size_t cb = 16 + (size_t)len + 0x10000;
    int rc = -1;

    buf = (unsigned char *)calloc(1, cb);
    if (!buf) return -2;
    make_header(buf, p, w, h);
    memcpy(buf + 16, stream, (size_t)len);
    if (CreateWS_Memory(&ws, buf, cb) != WMP_errSuccess) { free(buf); return -3; }

    memset(&ii, 0, sizeof ii);
    memset(&scp, 0, sizeof scp);
    scp.pWStream = ws;
    if (ImageStrDecGetInfo(&ii, &scp) != ICERR_OK) { rc = -4; goto done; }
    ii.cfColorFormat = CF_RGB;
    ii.bdBitDepth = BD_8;
    ii.cBitsPerUnit = 32;
    ii.bRGB = bRGB;
    ii.cLeadingPadding = 0;
    ii.cROILeftX = 0; ii.cROITopY = 0;
    ii.cROIWidth = ii.cWidth; ii.cROIHeight = ii.cHeight;
    ii.cThumbnailWidth = ii.cWidth; ii.cThumbnailHeight = ii.cHeight;
    ii.oOrientation = O_NONE;
    ii.cPostProcStrength = 0;
    ii.fPaddedUserBuffer = FALSE;
    scp.uAlphaMode = p->alpha ? 2 : 0;
    scp.sbSubband = SB_ALL;
    scp.bVerbose = FALSE;
    if (ImageStrDecInit(&ii, &scp, &ctx) != ICERR_OK) { rc = -5; goto done; }
    memset(&bi, 0, sizeof bi);
    bi.pv = out;
    bi.cLine = (size_t)h;
    bi.cbStride = (size_t)w * 4;
    {
        /* REENTRANT_MODE: one macroblock row per call, with one row of delay (as the engine's
         * loop and jxrlib's glue both do). */
        size_t row, rows = ((size_t)h + 15) / 16 + 1, lines = 0;
        for (row = 0; row < rows; ++row) {
            bi.uiFirstMBRow = row;
            bi.uiLastMBRow = row;
            if (ImageStrDecDecode(ctx, &bi, &lines) != ICERR_OK) { rc = -6; ImageStrDecTerm(ctx); goto done; }
        }
    }
    ImageStrDecTerm(ctx);
    rc = 0;
done:
    ws->Close(&ws);
    free(buf);
    return rc;
}
