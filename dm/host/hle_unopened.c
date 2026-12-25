// SDK functions which the SDK would answer through a service session. The host takes over each service's Initialize, so no session exists, and the function jumps through a null pointer
// or aborts. Found by calling every function without a handler in an emulator (unopened.py): these are the ones a game may call. The answers are those of a console with no network, camera or pictures.
#include "hle.h"
#define TAKEN(m, note, id) HLE_FORCE(m, note, Result, id, void) { return RES_OK; }
#define FAILS(m, note, id) HLE_FORCE(m, note, Result, id, void) { return RES_FAIL; }
#define NOTHING(m, note, id) HLE_FORCE(m, note, uint64_t, id, void) { return 0; }   // void, false or 0
#define ONE(m, note, id) HLE_FORCE(m, note, float, id, void) { return 1.0f; }
#define NO_LIST1(m, note, id) HLE_FORCE(m, note, Result, id, int *count) { if (count) *count = 0; return RES_OK; }
#define NO_LIST1_64(m, note, id) HLE_FORCE(m, note, Result, id, uint64_t *span) { if (span) span[0] = span[1] = 0; return RES_OK; }
#define NO_LIST2(m, note, id) HLE_FORCE(m, note, Result, id, void *list, int *count) { (void)list; if (count) *count = 0; return RES_FAIL; }

// ---------- ldn: a setting is taken, so a game that insists on it goes on; a frame or a connection fails, as in hle_offline.c ----------
TAKEN("_ZN2nn3ldn20AddAcceptFilterEntryERKNS0_8NodeInfoE", "local wireless setting: nothing to set", h_un_ldnAddAcceptFilterEntry)
TAKEN("_ZN2nn3ldn17ClearAcceptFilterEv", "local wireless setting: nothing to set", h_un_ldnClearAcceptFilter)
TAKEN("_ZN2nn3ldn18DisableActionFrameEv", "local wireless setting: nothing to set", h_un_ldnDisableActionFrame)
TAKEN("_ZN2nn3ldn17EnableActionFrameERKNS0_19ActionFrameSettingsE", "local wireless setting: nothing to set", h_un_ldnEnableActionFrame)
TAKEN("_ZN2nn3ldn12ResetTxPowerEv", "local wireless setting: nothing to set", h_un_ldnResetTxPower)
TAKEN("_ZN2nn3ldn14SetHomeChannelEi", "local wireless setting: nothing to set", h_un_ldnSetHomeChannel)
TAKEN("_ZN2nn3ldn16SetOperationModeENS0_13OperationModeE", "local wireless setting: nothing to set", h_un_ldnSetOperationMode)
TAKEN("_ZN2nn3ldn11SetProtocolENS0_8ProtocolE", "local wireless setting: nothing to set", h_un_ldnSetProtocol)
TAKEN("_ZN2nn3ldn10SetTxPowerEi", "local wireless setting: nothing to set", h_un_ldnSetTxPower)
TAKEN("_ZN2nn3ldn22SetWirelessAudioPolicyENS_4util7BitPackIjNS0_24WirelessAudioPolicyFieldEEE", "local wireless setting: nothing to set", h_un_ldnSetWirelessAudioPolicy)
TAKEN("_ZN2nn3ldn27SetWirelessControllerPolicyENS_4util7BitPackIjNS0_29WirelessControllerPolicyFieldEEE", "local wireless setting: nothing to set", h_un_ldnSetWirelessControllerPolicy)
TAKEN("_ZN2nn3ldn32SetWirelessControllerRestrictionENS0_29WirelessControllerRestrictionE", "local wireless setting: nothing to set", h_un_ldnSetWirelessControllerRestriction)
FAILS("_ZN2nn3ldn15RecvActionFrameEPvPmPNS0_10MacAddressES4_PiS5_mNS_4util10BitFlagSetILi32ENS0_11MessageFlagEEE", "local wireless frame: not sent, none received", h_un_ldnRecvActionFrame)
FAILS("_ZN2nn3ldn15SendActionFrameENS0_10MacAddressES1_PKvmiNS_4util10BitFlagSetILi32ENS0_11MessageFlagEEE", "local wireless frame: not sent, none received", h_un_ldnSendActionFrame)

// ---------- irsensor: no camera (hle_offline.c) ----------
NOTHING("_ZN2nn8irsensor23GetImageProcessorStatusERKNS0_14IrCameraHandleE", "IR camera (cut): stopped", h_un_irsensorGetImageProcessorStatus)
NOTHING("_ZN2nn8irsensor20InitializeForLibraryERKNS0_14IrCameraHandleE", "IR camera (cut): stopped", h_un_irsensorInitializeForLibrary)
NOTHING("_ZN2nn8irsensor28ResetPulseRateProcessorStateERKNS0_14IrCameraHandleE", "IR camera (cut): stopped", h_un_irsensorResetPulseRateProcessorState)
NOTHING("_ZN2nn8irsensor23StopImageProcessorAsyncERKNS0_14IrCameraHandleE", "IR camera (cut): stopped", h_un_irsensorStopImageProcessorAsync)
NO_LIST2("_ZN2nn8irsensor36GetAdaptiveClusteringProcessorStatesEPNS0_32AdaptiveClusteringProcessorStateEPiilRKNS0_14IrCameraHandleE", "IR camera (cut): 0 states", h_un_irsensorGetAdaptiveClusteringProcessorStates)
NO_LIST2("_ZN2nn8irsensor48GetHandAnalysisSilhouetteStateWithFullFrameShapeEPNS0_45HandAnalysisSilhouetteStateWithFullFrameShapeEPiilRKNS0_14IrCameraHandleE", "IR camera (cut): 0 states", h_un_irsensorGetHandAnalysisSilhouetteStateWithFullFrameShape)
NO_LIST2("_ZN2nn8irsensor32GetPointingProcessorMarkerStatesEPNS0_28PointingProcessorMarkerStateEPiiRKNS0_14IrCameraHandleE", "IR camera (cut): 0 states", h_un_irsensorGetPointingProcessorMarkerStates)
NO_LIST2("_ZN2nn8irsensor26GetPointingProcessorStatesEPNS0_22PointingProcessorStateEPiiRKNS0_14IrCameraHandleE", "IR camera (cut): 0 states", h_un_irsensorGetPointingProcessorStates)
NO_LIST2("_ZN2nn8irsensor28GetTeraPluginProcessorStatesEPNS0_24TeraPluginProcessorStateEPiiljiRKNS0_14IrCameraHandleE", "IR camera (cut): 0 states", h_un_irsensorGetTeraPluginProcessorStates)
FAILS("_ZN2nn8irsensor27GetClusteringProcessorStateEPNS0_24ClusteringProcessorStateERKNS0_14IrCameraHandleE", "IR camera (cut)", h_un_irsensorGetClusteringProcessorState)
FAILS("_ZN2nn8irsensor22GetIrLedProcessorStateERKNS0_14IrCameraHandleE", "IR camera (cut)", h_un_irsensorGetIrLedProcessorState)
FAILS("_ZN2nn8irsensor23GetMomentProcessorStateEPNS0_20MomentProcessorStateERKNS0_14IrCameraHandleE", "IR camera (cut)", h_un_irsensorGetMomentProcessorState)
FAILS("_ZN2nn8irsensor26GetPulseRateProcessorStateEPNS0_23PulseRateProcessorStateERKNS0_14IrCameraHandleE", "IR camera (cut)", h_un_irsensorGetPulseRateProcessorState)
FAILS("_ZN2nn8irsensor30RunAdaptiveClusteringProcessorERKNS0_14IrCameraHandleERKNS0_33AdaptiveClusteringProcessorConfigE", "IR camera (cut)", h_un_irsensorRunAdaptiveClusteringProcessor)
FAILS("_ZN2nn8irsensor17RunIrLedProcessorERKNS0_14IrCameraHandleERKNS0_20IrLedProcessorConfigE", "IR camera (cut)", h_un_irsensorRunIrLedProcessor)
FAILS("_ZN2nn8irsensor20RunPointingProcessorERKNS0_14IrCameraHandleE", "IR camera (cut)", h_un_irsensorRunPointingProcessor)
FAILS("_ZN2nn8irsensor22RunTeraPluginProcessorERKNS0_14IrCameraHandleERKNS0_25TeraPluginProcessorConfigE", "IR camera (cut)", h_un_irsensorRunTeraPluginProcessor)

// ---------- album: the host has none (hle_offline.c) ----------
NO_LIST1("_ZN2nn5album21GetAlbumMovieFileListEPiPNS0_14AlbumFileEntryEi", "album: no pictures or films", h_un_albumGetAlbumMovieFileList)
NO_LIST1("_ZN2nn5album26GetAlbumScreenshotFileListEPiPNS0_14AlbumFileEntryEi", "album: no pictures or films", h_un_albumGetAlbumScreenshotFileList)
NO_LIST1("_ZN2nn5album26GetAlbumScreenshotFileListEPiPNS0_14AlbumFileEntryEiRKNS_7account3UidE", "album: no pictures or films", h_un_albumGetAlbumScreenshotFileList2)
NO_LIST1("_ZN2nn5album29GetAllAlbumScreenshotFileListEPiPNS0_14AlbumFileEntryEi", "album: no pictures or films", h_un_albumGetAllAlbumScreenshotFileList)
NO_LIST1_64("_ZN2nn5album26GetAlbumScreenshotFileListEPNS_4SpanINS0_14AlbumFileEntryEEES3_PKS2_NS0_13FileListOrderE", "album: no pictures", h_un_albumGetAlbumScreenshotFileList3)
FAILS("_ZN2nn5album23GetAlbumMovieStreamSizeEPmNS0_17MovieStreamHandleE", "album: none, fails", h_un_albumGetAlbumMovieStreamSize)
FAILS("_ZN2nn5album20InitializeMovieMakerEPvm", "album: none, fails", h_un_albumInitializeMovieMaker)
FAILS("_ZN2nn5album21InitializeMovieWriterEPvm", "album: none, fails", h_un_albumInitializeMovieWriter)
FAILS("_ZN2nn5album14LoadAlbumImageEPiS1_PNS0_18AlbumFileAttributeEPmPvmS5_mS5_mRKNS0_14AlbumFileEntryE", "album: none, fails", h_un_albumLoadAlbumImage)
FAILS("_ZN2nn5album14LoadAlbumImageEPiS1_PNS0_18AlbumFileAttributeEPvmS4_mRKNS0_14AlbumFileEntryE", "album: none, fails", h_un_albumLoadAlbumImage2)
FAILS("_ZN2nn5album14LoadAlbumImageEPiS1_PmPvmS3_mS3_mRKNS0_14AlbumFileEntryE", "album: none, fails", h_un_albumLoadAlbumImage3)
FAILS("_ZN2nn5album14LoadAlbumImageEPiS1_PvmS2_mRKNS0_14AlbumFileEntryE", "album: none, fails", h_un_albumLoadAlbumImage4)
FAILS("_ZN2nn5album23LoadAlbumThumbnailImageEPiS1_PNS0_18AlbumFileAttributeEPmPvmS5_mS5_mRKNS0_14AlbumFileEntryE", "album: none, fails", h_un_albumLoadAlbumThumbnailImage)
FAILS("_ZN2nn5album23LoadAlbumThumbnailImageEPiS1_PNS0_18AlbumFileAttributeEPvmS4_mRKNS0_14AlbumFileEntryE", "album: none, fails", h_un_albumLoadAlbumThumbnailImage2)
FAILS("_ZN2nn5album23LoadAlbumThumbnailImageEPiS1_PmPvmS3_mS3_mRKNS0_14AlbumFileEntryE", "album: none, fails", h_un_albumLoadAlbumThumbnailImage3)
FAILS("_ZN2nn5album23LoadAlbumThumbnailImageEPiS1_PvmS2_mRKNS0_14AlbumFileEntryE", "album: none, fails", h_un_albumLoadAlbumThumbnailImage4)
FAILS("_ZN2nn5album25PrecheckToStartMovieMakerEm", "album: none, fails", h_un_albumPrecheckToStartMovieMaker)
FAILS("_ZN2nn5album26PrecheckToStartMovieWriterEm", "album: none, fails", h_un_albumPrecheckToStartMovieWriter)

// ---------- account, friends, web, err: online or a console screen, unavailable ----------
FAILS("_ZN2nn7account36CheckNetworkServiceAvailabilityAsyncEPNS0_12AsyncContextE", "network service account (cut)", h_un_accountCheckNetworkServiceAvailabilityAsync)
FAILS("_ZN2nn7account36CheckNetworkServiceAvailabilityAsyncEPNS0_12AsyncContextERKNS0_27SystemProgramIdentificationE", "network service account (cut)", h_un_accountCheckNetworkServiceAvailabilityAsync2)
FAILS("_ZN2nn7account49LoadSignedDeviceIdentifierCacheForNintendoAccountEPNS0_22SignedDeviceIdentifierE", "network service account (cut)", h_un_accountLoadSignedDeviceIdentifierCacheForNintendoAccount)
FAILS("_ZN2nn7account59ShowLicenseRequirementsForNetworkServiceForUnspecifiedUsersERKNS_3err9ErrorCodeE", "network service account (cut)", h_un_accountShowLicenseRequirementsForNetworkServiceForUnspecifiedUsers)
FAILS("_ZN2nn7account59ShowLicenseRequirementsForNetworkServiceWithUserContextImplERKNS0_3UidEPKvm", "network service account (cut)", h_un_accountShowLicenseRequirementsForNetworkServiceWithUserContextImpl)
NO_LIST1("_ZN2nn7friends13GetFriendListEPiPNS_7account23NetworkServiceAccountIdEiiRKNS0_12FriendFilterE", "friend list: empty", h_un_friendsGetFriendList)
NO_LIST1("_ZN2nn7friends13GetFriendListEPiPNS_7account23NetworkServiceAccountIdERKNS2_3UidEiiRKNS0_12FriendFilterE", "friend list: empty", h_un_friendsGetFriendList2)
FAILS("_ZN2nn7friends14ShowAddFriendsERKNS_7account3UidE", "friends applet (cut)", h_un_friendsShowAddFriends)
FAILS("_ZN2nn7friends13ShowMyProfileERKNS_7account3UidE", "friends applet (cut)", h_un_friendsShowMyProfile)
FAILS("_ZN2nn7friends28ShowReceivedInvitationDetailERKNS_7account3UidERKNS0_18FriendInvitationIdERKNS0_23FriendInvitationGroupIdE", "friends applet (cut)", h_un_friendsShowReceivedInvitationDetail)
FAILS("_ZN2nn7friends21StartFriendInvitationERKNS_7account3UidEiRKNS0_37FriendInvitationGameModeDescriptionV2EPKvm", "friends applet (cut)", h_un_friendsStartFriendInvitation)
FAILS("_ZN2nn7friends21StartFriendInvitationENS0_24FriendInvitationViewModeERKNS_7account3UidEiRKNS0_35FriendInvitationGameModeDescriptionEPKvm", "friends applet (cut)", h_un_friendsStartFriendInvitation2)
FAILS("_ZN2nn7friends21StartFriendInvitationENS0_24FriendInvitationViewModeERKNS_7account3UidEiRKNS0_37FriendInvitationGameModeDescriptionV2EPKvm", "friends applet (cut)", h_un_friendsStartFriendInvitation3)
FAILS("_ZN2nn7friends28StartSendingFriendInvitationERKNS_7account3UidEPKNS1_23NetworkServiceAccountIdEiRKNS0_37FriendInvitationGameModeDescriptionV2EPKvm", "friends applet (cut)", h_un_friendsStartSendingFriendInvitation)
HLE_FORCE("_ZN2nn3web35ShowApplicationLegalInformationPageEPNS0_26OfflineHtmlPageReturnValueERKNS0_38ShowApplicationLegalInformationPageArgE", "legal information page: not shown, closed at once as with B", Result, h_un_webShowApplicationLegalInformationPage, void *rv, const void *arg) { (void)arg; return WEB_CLOSED(rv); }
HLE_FORCE("_ZN2nn3web13ShowSharePageEPNS0_20SharePageReturnValueERKNS0_16ShowSharePageArgE", "share page (cut)", Result, h_un_webShowSharePage, void) { return RES_WEB_NONE; }
NOTHING("_ZN2nn3err21ReportMultimediaErrorENS_6ResultERKN5movie25MultimediaTelemetryReportE", "error report: not sent", h_un_errReportMultimediaError)
NOTHING("_ZN2nn3err15ReportNplnErrorENS_6ResultE", "error report: not sent", h_un_errReportNplnError)

FAILS("_ZN2nn7account34LoadNetworkServiceLicenseInfoAsyncEPNS0_37AsyncNetworkServiceLicenseInfoContextERKNS0_10UserHandleE", "network service licence (cut): the request fails at once", h_un_accountLoadLicense)
FAILS("_ZN2nn7account42NintendoAccountAuthorizationRequestContext9GetResultEv", "authorization result; always fails (hle_account.c)", h_un_accountNaGetResult)
FAILS("_ZNK2nn7account42NintendoAccountAuthorizationRequestContext9GetResultEv", "authorization result; always fails (hle_account.c)", h_un_accountNaGetResultC)
FAILS("_ZN2nn7account42NintendoAccountAuthorizationRequestContext12GetRawResultEv", "authorization result; always fails (hle_account.c)", h_un_accountNaGetRaw)
FAILS("_ZNK2nn7account42NintendoAccountAuthorizationRequestContext12GetRawResultEv", "authorization result; always fails (hle_account.c)", h_un_accountNaGetRawC)
TAKEN("_ZN2nn3ssl10InitializeEj", "as Initialize(): succeeds, creates no session (cut)", h_un_sslInitializeN)
NOTHING("_ZN2nn2ec40ShowShopApplicationInformationForUpgradeENS_13ApplicationIdENS0_14UpgradeEditionE", "shop upgrade page, out of scope; no-op", h_un_ecUpgradeApp)
NOTHING("_ZN2nn2ec40ShowShopApplicationInformationForUpgradeENS_13ApplicationIdENS0_14UpgradeEditionERKNS_7account10UserHandleE", "shop upgrade page, out of scope; no-op", h_un_ecUpgradeAppUser)

// ---------- streamplay (GameShare): the host opens no session (hle_misc.c), so a session cannot be opened and there is no guest ----------
FAILS("_ZN2nn10streamplay31OpenSessionWithMatchmakeSupportEPNS0_11SessionInfoERKNS0_15MatchmakeConfigE", "game sharing (cut): no session", h_un_stplOpen)
FAILS("_ZN2nn10streamplay31OpenSessionWithMatchmakeSupportEPNS0_11SessionInfoERKNS0_15MatchmakeConfigENS0_18StreamingFrameRateE", "game sharing (cut): no session", h_un_stplOpenRate)
FAILS("_ZN2nn10streamplay14StartStreamingEv", "game sharing (cut): no session", h_un_stplStart)
FAILS("_ZN2nn10streamplay13GetGuestNsaIdEPNS_7account23NetworkServiceAccountIdENS0_7GuestIdE", "game sharing (cut): no guest", h_un_stplNsaId)
FAILS("_ZN2nn10streamplay16GetGuestNicknameEPNS_7account8NicknameENS0_7GuestIdE", "game sharing (cut): no guest", h_un_stplNickname)
FAILS("_ZN2nn10streamplay20GetGuestProfileImageEPmPvmNS0_7GuestIdE", "game sharing (cut): no guest", h_un_stplImage)
NOTHING("_ZN2nn10streamplay12CloseSessionEv", "game sharing (cut): no session to close", h_un_stplClose)
NOTHING("_ZN2nn10streamplay16SetLayerUserDataENS0_7GuestIdEm", "game sharing (cut): no guest", h_un_stplUserData)
NOTHING("_ZN2nn10streamplay52SetLayerNextHdrExtendedContentLuminanceRangeMetadataENS0_7GuestIdEtt", "game sharing (cut): no guest", h_un_stplHdrExt)
NOTHING("_ZN2nn10streamplay52SetLayerNextHdrStandardContentLuminanceRangeMetadataENS0_7GuestIdEtt", "game sharing (cut): no guest", h_un_stplHdrStd)
NOTHING("_ZN2nn10streamplay30SetGuestTouchScreenOutputRangeEii", "game sharing (cut): no guest", h_un_stplTouchRange)
NOTHING("_ZN2nn10streamplay33GetGuestAudioStreamFreeFrameCountENS0_7GuestIdE", "game sharing (cut): no guest's sound", h_un_stplAudioFree)
NOTHING("_ZN2nn10streamplay35GetGuestAudioStreamFilledFrameCountENS0_7GuestIdE", "game sharing (cut): no guest's sound", h_un_stplAudioFilled)
NOTHING("_ZN2nn10streamplay37GetGuestAudioStreamCapacityFrameCountEv", "game sharing (cut): no guest's sound", h_un_stplAudioCapacity)
NOTHING("_ZN2nn10streamplay21WriteGuestAudioStreamENS0_7GuestIdEPKvi", "game sharing (cut): no guest's sound", h_un_stplAudioWrite)

// ---------- settings, time ----------
NOTHING("_ZN2nn8settings19GetTextToSpeechFlagEv", "text to speech off; keyboard layout: the host has one", h_un_settingsGetTextToSpeechFlag)
NOTHING("_ZN2nn8settings29GetTextToSpeechVoiceTypeForUiEv", "text to speech off; keyboard layout: the host has one", h_un_settingsGetTextToSpeechVoiceTypeForUi)
NOTHING("_ZN2nn8settings31SetApplicationOwnKeyboardLayoutENS0_14KeyboardLayoutE", "text to speech off; keyboard layout: the host has one", h_un_settingsSetApplicationOwnKeyboardLayout)
ONE("_ZN2nn8settings25GetTextToSpeechVoiceSpeedEv", "text to speech: normal", h_un_settingsGetTextToSpeechVoiceSpeed)
ONE("_ZN2nn8settings26GetTextToSpeechVoiceVolumeEv", "text to speech: normal", h_un_settingsGetTextToSpeechVoiceVolume)
NOTHING("_ZN2nn4time38CancelEnsuringNetworkClockAvailabilityEv", "network clock: nothing to cancel", h_un_timeCancelEnsuringNetworkClockAvailability)
HLE_FORCE("_ZN2nn4time30EnsureNetworkClockAvailabilityEv", "network clock: offline, fails (DM_ONLINE=1: succeeds)", Result, h_un_timeEnsure, void) { return dm_online() ? RES_OK : RES_FAIL; }
HLE_FORCE("_ZN2nn8irsensor28CheckFirmwareUpdateNecessityEPbRKNS0_14IrCameraHandleE", "IR camera (cut): no update", Result, h_un_irsFirmware, uint8_t *needed, const void *h) { (void)h; if (needed) *needed = 0; return RES_FAIL; }

// ---------- web::OfflineWebSession and WebSession: a page beside the game. It is closed as soon as it opens: the exit event is signalled, no message arrives ----------
static void *web_closed(void) { static _Alignas(16) uint8_t ev[0x100]; hle_bind_system_event(ev, 0); hle_signal_system_event(ev); return ev; }
#define WEB_SESSION(c, start, wait, id, own) \
    HLE_FORCE("_ZN2nn3web" c "5StartEPPNS_2os15SystemEventTypeERKNS0_" start "E", "web page session (cut): closed at once", Result, h_##id##_Start, void *s, void **exit_event) { (void)s; *exit_event = web_closed(); return RES_OK; } \
    HLE_FORCE("_ZN2nn3web" c "6AppearEv", "web page session (cut): not shown", unsigned, h_##id##_Appear, void *s) { (void)s; return 0; } \
    HLE_FORCE("_ZN2nn3web" c "8FinalizeEv", "web page session (cut)", void, h_##id##_Finalize, void *s) { (void)s; } \
    HLE_FORCE("_ZNK2nn3web" c "16NeedsWaitForExitEv", "web page session (cut): closed", unsigned, h_##id##_Needs, const void *s) { (void)s; return 0; } \
    HLE_FORCE("_ZN2nn3web" c "11RequestExitEv", "web page session (cut): closed", void, h_##id##_Exit, void *s) { (void)s; } \
    HLE_FORCE("_ZN2nn3web" c "11WaitForExitEPNS0_" wait "E", "web page session (cut): closed", Result, h_##id##_Wait, void *s, void *rv) { (void)s; return (own) ? WEB_CLOSED(rv) : RES_WEB_NONE; } \
    HLE_FORCE("_ZN2nn3web" c "24TryReceiveContentMessageEPmPcm", "web page session (cut): no message", unsigned, h_##id##_Recv, void *s, uint64_t *n, char *b, size_t max) { (void)s; (void)b; (void)max; if (n) *n = 0; return 0; } \
    HLE_FORCE("_ZN2nn3web" c "21TrySendContentMessageEPKcm", "web page session (cut): not sent", unsigned, h_##id##_Send, void *s, const char *b, size_t n) { (void)s; (void)b; (void)n; return 0; }
WEB_SESSION("17OfflineWebSession", "22ShowOfflineHtmlPageArg", "26OfflineHtmlPageReturnValue", ows, 1)
WEB_SESSION("10WebSession", "14ShowWebPageArg", "18WebPageReturnValue", ws, 0)
