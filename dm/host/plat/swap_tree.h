// The two repeatable passes used by the Android save swap and by a list commit on every host.
// All stage 1 passes must finish durably before stage 2 takes the first file out of a copy.
#pragma once
#include <ftw.h>

// The next entry with errno 0 before it, so NULL with errno set is a folder that could not be read to its end: counted as the end, files would be missed without a word
static struct dirent *next_entry(DIR *d) { errno = 0; return readdir(d); }
static int swap_rm_cb(const char *p, const struct stat *st, int f, struct FTW *w) { (void)st; (void)f; (void)w; return remove(p); }
static int swap_rm_tree(const char *p) {
#ifdef __APPLE__
    struct stat st;   // macOS nftw needs a directory as its root
    if (!lstat(p, &st) && !S_ISDIR(st.st_mode)) return unlink(p);
#endif
    return nftw(p, swap_rm_cb, 16, FTW_DEPTH | FTW_PHYS);
}

static int swap_stage1(const char *a, const char *b, int (*sync_folder)(const char *)) {   // remove from b what a does not have
    DIR *d = opendir(b); if (!d) return errno == ENOENT ? 0 : -1;
    int r = 0;
    for (struct dirent *e; !r && (e = next_entry(d));) {
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        char pa[4096], pb[4096];
        if (snprintf(pa, sizeof pa, "%s/%s", a, e->d_name) >= (int)sizeof pa || snprintf(pb, sizeof pb, "%s/%s", b, e->d_name) >= (int)sizeof pb) { r = -1; errno = ENAMETOOLONG; break; }
        struct stat sa, sb;
        if (lstat(pb, &sb)) { if (errno != ENOENT) r = -1; continue; }
        if (lstat(pa, &sa)) r = errno == ENOENT ? swap_rm_tree(pb) : -1;   // only what a surely lacks is deleted
        else if (S_ISDIR(sb.st_mode) && S_ISDIR(sa.st_mode)) r = swap_stage1(pa, pb, sync_folder);
        else if (S_ISDIR(sb.st_mode) != S_ISDIR(sa.st_mode)) r = swap_rm_tree(pb);   // a file where a directory is or the reverse
    }
    if (!r && errno) r = -1;
    int er = errno; closedir(d); errno = er; return !r && sync_folder ? sync_folder(b) : r;
}
static int swap_stage2(const char *a, const char *b, int (*sync_folder)(const char *)) {   // move a's files over b's
    DIR *d = opendir(a); if (!d) return errno == ENOENT ? 0 : -1;
    int r = 0;
    for (struct dirent *e; !r && (e = next_entry(d));) {
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        char pa[4096], pb[4096];
        if (snprintf(pa, sizeof pa, "%s/%s", a, e->d_name) >= (int)sizeof pa || snprintf(pb, sizeof pb, "%s/%s", b, e->d_name) >= (int)sizeof pb) { r = -1; errno = ENAMETOOLONG; break; }
        struct stat sa; if (lstat(pa, &sa)) { if (errno != ENOENT) r = -1; continue; }
        if (S_ISDIR(sa.st_mode)) {
            struct stat sb;
            if (mkdir(pb, sa.st_mode & 07777) && (errno != EEXIST || (sync_folder && (lstat(pb, &sb) || !S_ISDIR(sb.st_mode))))) r = -1;
            else if (!(r = swap_stage2(pa, pb, sync_folder))) rmdir(pa);
        }
        else r = rename(pa, pb);
    }
    if (!r && errno) r = -1;
    int er = errno; closedir(d); errno = er; return !r && sync_folder ? sync_folder(b) : r;
}
