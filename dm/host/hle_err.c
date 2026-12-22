// nn::err: the error applet. On a console it shows the error's code (and an application error's own messages) and the game waits until the player closes it. The front end shows them
// (front_message, front.h) and the call waits as there; before, they were only logged, and a game that stopped after its message looked like one that hung or closed by itself.
// With no front end, or with scripted input (DM_KEYS, DM_CTL: nobody there to close it), the call returns at once. Network errors stay in the log (hle_offline.c)
#include "hle.h"
#include "front.h"

__attribute__((weak)) int front_message(const char *title, const char *text) { (void)title; (void)text; return -1; }

static void err_show(const char *title, const char *text) {
    static pthread_mutex_t one = PTHREAD_MUTEX_INITIALIZER;   // one dialog at a time
    const char *keys = getenv("DM_KEYS"), *ctl = getenv("DM_CTL");
    LOG("game shows an error: %s%s%s", title, *text ? ": " : "", text);
    if ((keys && *keys) || (ctl && *ctl)) return;
    dm_thread_native_wait(1);
    pthread_mutex_lock(&one);
    front_message(title, text);
    pthread_mutex_unlock(&one);
    dm_thread_native_wait(0);
}
// nn::err::ErrorCode: {category, number}, one register. Shown as GetErrorCodeString writes it: categories 2000 to 2999 and numbers to 9999, anything else as 2999-9999
static void err_show_code(uint32_t category, uint32_t number) {
    if (category < 2000 || category > 2999 || number > 9999) { category = 2999; number = 9999; }
    char title[32]; snprintf(title, sizeof title, "%04u-%04u", category, number);
    err_show(title, "");
}
static void err_show_result(Result r) { err_show_code(2000 + (r & 0x1ff), r >> 9 & 0x1fff); }   // as ConvertResultToErrorCode

HLE_FORCE("_ZN2nn3err9ShowErrorENS_6ResultE", "error applet: the result's code, until the player closes it", void, h_err_ShowError, Result r) {
    DM_APPLET("error"); LOG("err::ShowError Result=%#x (module %u, description %u)", r, r & 0x1ff, (r >> 9) & 0x1fff); err_show_result(r);
}
HLE_FORCE("_ZN2nn3err9ShowErrorENS0_9ErrorCodeE", "error applet: the code, until the player closes it", void, h_err_ShowCode, uint64_t code) { DM_APPLET("error"); err_show_code((uint32_t)code, (uint32_t)(code >> 32)); }
// ErrorResultVariant: the state (1 a Result, 2 an ErrorCode), the value at +4
HLE_FORCE("_ZN2nn3err9ShowErrorERKNS0_18ErrorResultVariantE", "error applet: the variant's code, until the player closes it", void, h_err_ShowVar, const uint32_t *v) {
    DM_APPLET("error");
    if (v[0] == 1) err_show_result(v[1]);
    else if (v[0] == 2) err_show_code(v[1], v[2]);
    else LOG("[RED] err::ShowError: a variant in state %u holds no error", v[0]);
}
// The results the SDK gives the applet for these three: module 162, descriptions 100 to 102
#define RES_APP_VERSION 0xc8a2u
#define RES_AOC_VERSION 0xcaa2u
#define RES_AOC_UPGRADE_VERSION 0xcca2u
HLE_FORCE("_ZN2nn3err39ShowUnacceptableApplicationVersionErrorEv", "game version error applet", void, h_err_AppVer, void) { DM_APPLET("error"); LOG("[RED] game asks to show an error: game version mismatch"); err_show_result(RES_APP_VERSION); }
HLE_FORCE("_ZN2nn3err40ShowUnacceptableAddOnContentVersionErrorEv", "add-on content version error applet", void, h_err_AocVer, void) { DM_APPLET("error"); LOG("[RED] game asks to show an error: add-on content version mismatch"); err_show_result(RES_AOC_VERSION); }
HLE_FORCE("_ZN2nn3err50ShowUnacceptableAddOnContentForUpgradeVersionErrorEv", "upgrade add-on too old error applet", void, h_err_AocUpgVer, void) {
    DM_APPLET("error"); LOG("[RED] game asks to show an error: its upgrade add-on content is older than this version of the game needs"); err_show_result(RES_AOC_UPGRADE_VERSION);
}
// The application's own error (Pokémon Legends: Z-A, SDK 19). ApplicationErrorArg: version 2 at +0, the error number at +8, the message at +0x14 and the longer one behind "Details"
// at +0x814, both UTF-8 in 0x800 bytes with their 0
enum { APP_VERSION = 2, APP_NUMBER = 8, APP_MESSAGE = 0x14, APP_DETAILS = 0x814, APP_TEXT = 0x800 };
HLE_FORCE("_ZN2nn3err20ShowApplicationErrorERKNS0_19ApplicationErrorArgE", "application error applet: the game's number and messages, until the player closes it", void, h_err_ShowApp, const uint8_t *arg) {
    DM_APPLET("error");
    if (arg[0] != APP_VERSION) { LOG("[RED] err::ShowApplicationError: argument version %u is not known; shown without its text", arg[0]); err_show("", ""); return; }
    uint32_t number; memcpy(&number, arg + APP_NUMBER, 4);
    const char *m = (const char *)arg + APP_MESSAGE, *d = (const char *)arg + APP_DETAILS;
    int mn = (int)strnlen(m, APP_TEXT), dn = (int)strnlen(d, APP_TEXT);
    if (mn == dn && !memcmp(m, d, (size_t)mn)) dn = 0;
    char title[16], text[2 * APP_TEXT + 3];
    snprintf(title, sizeof title, "%u", number); snprintf(text, sizeof text, "%.*s%s%.*s", mn, m, mn && dn ? "\n\n" : "", dn, d);
    err_show(title, text);
}
