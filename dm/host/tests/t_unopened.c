// hle_unopened.c: what a game reads after a call which the SDK could only answer through a session. No list may hold a count nobody wrote, and a web page session has to end by itself
#include "../hle_unopened.c"
static void *g_bound, *g_signalled;
void hle_bind_system_event(void *ev, int autoclear) { (void)autoclear; g_bound = ev; }
void hle_signal_system_event(void *ev) { if (ev == g_bound) g_signalled = ev; }
static int checks, fails;
#define CHECK(c, s) do { checks++; if (!(c)) { fails++; printf("✗ %s\n", s); } } while (0)
int main(void) {
    CHECK(h_un_ldnSetProtocol() == RES_OK && h_un_ldnSetWirelessControllerRestriction() == RES_OK && h_un_ldnSetOperationMode() == RES_OK, "local wireless settings are taken");
    CHECK(h_un_ldnSendActionFrame() != RES_OK, "a frame is not sent");
    int n = 77; CHECK(h_un_albumGetAlbumScreenshotFileList(&n) == RES_OK && n == 0, "the album is empty");
    n = 77; CHECK(h_un_friendsGetFriendList(&n) == RES_OK && n == 0, "the friend list is empty");
    n = 77; CHECK(h_un_irsensorGetPointingProcessorStates(NULL, &n) != RES_OK && n == 0, "the infrared camera has no states");
    uint64_t span[2] = {1, 7}; CHECK(h_un_albumGetAlbumScreenshotFileList3(span) == RES_OK && !span[1], "the album is empty, as a span");
    uint8_t needed = 1; CHECK(h_un_irsFirmware(&needed, NULL) != RES_OK && !needed, "no camera firmware update");
    CHECK(h_un_accountNaGetResult() != RES_OK && h_un_accountLoadLicense() != RES_OK && h_un_sslInitializeN() == RES_OK, "an online request fails, the library itself starts");
    CHECK(h_un_stplOpen() != RES_OK && h_un_stplStart() != RES_OK && !h_un_stplAudioFree(), "game sharing: no session, no room for a guest's sound");
    CHECK(h_un_settingsGetTextToSpeechVoiceSpeed() == 1.0f && !h_un_settingsGetTextToSpeechFlag(), "text to speech: off, normal speed");
    void *session = NULL, *ev = NULL; uint64_t size = 9;
    CHECK(h_ws_Start(&session, &ev) == RES_OK && ev && ev == g_signalled, "a web page session: its exit event is signalled, so waiting for it ends");
    CHECK(!h_ws_Needs(&session) && !h_ws_Recv(&session, &size, NULL, 0) && !size && h_ws_Wait(&session, NULL) != RES_OK, "closed, with no message");
    printf("unopened: %d checks, %d failed\n", checks, fails); return fails != 0;
}
