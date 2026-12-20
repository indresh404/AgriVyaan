import 'package:flutter/foundation.dart';

/// Lets the voice assistant switch the main app tab after it closes.
class AppShellController {
  AppShellController._();

  static final ValueNotifier<int> tabIndex = ValueNotifier<int>(0);

  static int? tabForRoute(String route) {
    switch (route.trim().toLowerCase()) {
      case 'home':
      case 'dashboard':
        return 0;
      case 'fields':
      case 'field':
      case 'my fields':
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
