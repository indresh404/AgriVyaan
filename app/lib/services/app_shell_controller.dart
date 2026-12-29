import 'package:flutter/foundation.dart';

/// Lets the voice assistant switch the main app tab after it closes.
class AppShellController {
  AppShellController._();

  static final ValueNotifier<int> tabIndex = ValueNotifier<int>(0);
  static final ValueNotifier<bool> aiOverlayVisible = ValueNotifier<bool>(
    false,
  );
  static final ValueNotifier<String?> aiOverlayMessage = ValueNotifier<String?>(
    null,
  );
  static final ValueNotifier<String?> highlightTarget = ValueNotifier<String?>(
    null,
  );
  static final ValueNotifier<int> highlightPulse = ValueNotifier<int>(0);
  static final ValueNotifier<int?> pendingAutoExplainTab = ValueNotifier<int?>(
    null,
  );
  static final ValueNotifier<String?> pendingAutoExplainMessage =
      ValueNotifier<String?>(null);
  static final ValueNotifier<bool> pendingOpenDroneBookingModal =
      ValueNotifier<bool>(false);
  static final ValueNotifier<String?> pendingDroneBookingFieldId =
      ValueNotifier<String?>(null);
  static final ValueNotifier<String?> selectedCropFieldId =
      ValueNotifier<String?>(null);

  static void requestOpenDroneBooking({String? fieldId}) {
    debugPrint('[NAV] Drone booking requested -> fieldId=$fieldId');
    pendingDroneBookingFieldId.value = fieldId;
    pendingOpenDroneBookingModal.value = true;
  }

  static void selectCropField(String fieldId) {
    selectedCropFieldId.value = fieldId;
  }

  static void requestPostNavExplain(int tab, {String? message}) {
    debugPrint('[NAV] Navigation requested -> tab=$tab');
    pendingAutoExplainMessage.value = message;
    pendingAutoExplainTab.value = tab;
  }

  static String? consumePostNavExplain(int tab) {
    if (pendingAutoExplainTab.value != tab) return null;
    final msg = pendingAutoExplainMessage.value ?? '';
    pendingAutoExplainTab.value = null;
    pendingAutoExplainMessage.value = null;
    return msg;
  }

  static void showAiOverlay({String? message, String? target}) {
    aiOverlayMessage.value = message;
    highlightTarget.value = target;
    highlightPulse.value = highlightPulse.value + 1;
    aiOverlayVisible.value = true;
  }

  static void clearHighlight() {
    highlightTarget.value = null;
  }

  static void hideAiOverlay() {
    aiOverlayVisible.value = false;
    aiOverlayMessage.value = null;
    highlightTarget.value = null;
    pendingAutoExplainTab.value = null;
    pendingAutoExplainMessage.value = null;
  }

  static int? tabForRoute(String route) {
    switch (route.trim().toLowerCase()) {
      case 'home':
      case 'dashboard':
      case 'book_drone':
      case 'book drone':
      case 'drone':
      case 'booking':
        return 0;
      case 'fields':
      case 'field':
      case 'my fields':
      case 'add_crop':
      case 'add crop':
        return 1;
      case 'stores':
      case 'store':
      case 'crop':
      case 'crops':
      case 'my crop':
      case 'crop health':
      case 'suggestions':
      case 'suggestion':
        return 2;
      case 'profile':
      case 'account':
      case 'settings':
        return 3;
      default:
        return null;
    }
  }

  static bool openRoute(String route) {
    final tab = tabForRoute(route);
    if (tab == null) return false;
    tabIndex.value = tab;
    return true;
  }
}
