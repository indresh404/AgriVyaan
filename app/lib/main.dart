import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';

import 'core/config/app_config.dart';
import 'models/farm_field.dart';
import 'models/models.dart';
import 'services/agent_controller.dart';
import 'services/agent_form_bridge.dart';
import 'services/app_state.dart';
import 'screens/add_field_screen.dart';
import 'screens/admin_screen.dart';
import 'screens/agent_screen.dart';
import 'screens/auth_screen.dart';
import 'screens/crop_form_screen.dart';
import 'screens/field_overview_screen.dart';
import 'screens/fields_screen.dart';
import 'screens/home_overview_screen.dart';
import 'screens/operator_screen.dart';
import 'screens/profile_screen.dart';
import 'screens/soil_health_card_upload_screen.dart';
import 'screens/suggestions_screen.dart';
import 'utils/app_theme.dart';

class AppBlueColors {
  static const Color primaryBlue = Color(0xFF0A66FF);
  static const Color darkBlue = Color(0xFF0048C4);
  static const Color softBlueSurface = Color(0xFFEAF2FF);
  static const Color glowBlue = Color(0xFF3B82F6);
}

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    await dotenv.load(fileName: ".env");
  } catch (e) {
    debugPrint("Could not load local .env file: $e");
    try {
      await dotenv.load(fileName: ".env.example");
    } catch (e2) {
      debugPrint("Could not load .env.example either: $e2");
    }
  }
  AppConfig.logStartupDiagnostic();
  runApp(const AgrivyaanApp());
}

class AgrivyaanApp extends StatelessWidget {
  const AgrivyaanApp({super.key});

  @override
  Widget build(BuildContext context) {
    final baseTheme = AppTheme.theme;

    return AppStateProvider(
      notifier: AppState(),
      child: MaterialApp(
        title: 'Agrivyaan',
        debugShowCheckedModeBanner: false,
        theme: baseTheme.copyWith(
          primaryColor: AppBlueColors.primaryBlue,
          colorScheme: baseTheme.colorScheme.copyWith(
            primary: AppBlueColors.primaryBlue,
            secondary: AppBlueColors.darkBlue,
            surface: Colors.white,
          ),
          progressIndicatorTheme: const ProgressIndicatorThemeData(
            color: AppBlueColors.primaryBlue,
            linearTrackColor: AppBlueColors.softBlueSurface,
            circularTrackColor: AppBlueColors.softBlueSurface,
          ),
          elevatedButtonTheme: ElevatedButtonThemeData(
            style: ElevatedButton.styleFrom(
              backgroundColor: AppBlueColors.primaryBlue,
              foregroundColor: Colors.white,
            ),
          ),
        ),
        home: const _StartupGate(),
      ),
    );
  }
}

class _StartupGate extends StatefulWidget {
  const _StartupGate();

  @override
  State<_StartupGate> createState() => _StartupGateState();
}

class _StartupGateState extends State<_StartupGate> {
  bool _minimumSplashTimeElapsed = false;
  bool _initialRouteResolved = false;
  bool _wasLoggedIn = false;
  bool _showingLoginSplash = false;

  @override
  void initState() {
    super.initState();
    Future<void>.delayed(const Duration(milliseconds: 2200), () {
      if (mounted) setState(() => _minimumSplashTimeElapsed = true);
    });
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    if (!_minimumSplashTimeElapsed || !appState.isSessionReady) {
      return const _SplashScreen();
    }

    // Initial app launch: the splash already ran, so route straight through.
    if (!_initialRouteResolved) {
      _initialRouteResolved = true;
      _wasLoggedIn = appState.isLoggedIn;
      return const AppShell();
    }

    // A new registration or login gets the same one-time splash before the
    // dashboard is revealed.
    if (!_wasLoggedIn && appState.isLoggedIn && !_showingLoginSplash) {
      _wasLoggedIn = true;
      _showingLoginSplash = true;
      Future<void>.delayed(const Duration(milliseconds: 2200), () {
        if (mounted) setState(() => _showingLoginSplash = false);
      });
      return const _SplashScreen();
    }
    _wasLoggedIn = appState.isLoggedIn;
    if (_showingLoginSplash) return const _SplashScreen();
    return const AppShell();
  }
}

class _SplashScreen extends StatelessWidget {
  const _SplashScreen();

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: Stack(
        fit: StackFit.expand,
        children: [
          const Image(
            image: AssetImage('assets/splash_screen.gif'),
            fit: BoxFit.cover,
          ),
          // Smooth bottom blue loader indicator during splash / session initialization
          Positioned(
            left: 0,
            right: 0,
            bottom: 54,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.9),
                    shape: BoxShape.circle,
                    boxShadow: [
                      BoxShadow(
                        color: AppBlueColors.primaryBlue.withValues(
                          alpha: 0.22,
                        ),
                        blurRadius: 16,
                        offset: const Offset(0, 6),
                      ),
                    ],
                  ),
                  child: const SizedBox(
                    width: 24,
                    height: 24,
                    child: CircularProgressIndicator(
                      strokeWidth: 2.8,
                      valueColor: AlwaysStoppedAnimation<Color>(
                        AppBlueColors.primaryBlue,
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Reusable pull-to-refresh wrapper with a sticky top background and blue loader
class StickyTopRefreshView extends StatelessWidget {
  final Widget background;
  final List<Widget> slivers;
  final Future<void> Function() onRefresh;
  final double edgeOffset;

  const StickyTopRefreshView({
    super.key,
    required this.background,
    required this.slivers,
    required this.onRefresh,
    this.edgeOffset = 0,
  });

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        Positioned(top: 0, left: 0, right: 0, child: background),
        RefreshIndicator(
          onRefresh: onRefresh,
          edgeOffset: edgeOffset + MediaQuery.of(context).padding.top,
          color: AppBlueColors.primaryBlue,
          backgroundColor: Colors.white,
          displacement: 36,
          child: CustomScrollView(
            physics: const AlwaysScrollableScrollPhysics(
              parent: ClampingScrollPhysics(),
            ),
            slivers: slivers,
          ),
        ),
      ],
    );
  }
}

/// Reusable centered/overlay blue loader widget for screens & async actions
class AppBlueLoader extends StatelessWidget {
  final String? message;
  final double size;

  const AppBlueLoader({super.key, this.message, this.size = 34});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: Colors.white,
              shape: BoxShape.circle,
              boxShadow: [
                BoxShadow(
                  color: AppBlueColors.primaryBlue.withValues(alpha: 0.18),
                  blurRadius: 18,
                  offset: const Offset(0, 6),
                ),
              ],
            ),
            child: SizedBox(
              width: size,
              height: size,
              child: const CircularProgressIndicator(
                strokeWidth: 3.2,
                valueColor: AlwaysStoppedAnimation<Color>(
                  AppBlueColors.primaryBlue,
                ),
              ),
            ),
          ),
          if (message != null) ...[
            const SizedBox(height: 12),
            Text(
              message!,
              style: const TextStyle(
                color: AppBlueColors.darkBlue,
                fontSize: 13.5,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class AppShell extends StatefulWidget {
  const AppShell({super.key});

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  static const int _tabHome = 0;
  static const int _tabFields = 1;
  static const int _tabVoice = 2;
  static const int _tabSuggestions = 3;
  static const int _tabProfile = 4;

  int _currentTabIndex = _tabHome;
  bool _isSwitchingTab = false;

  late final AgentController _agent;
  AppState? _appState;
  bool _wasLoggedIn = false;
  bool _formRouteOpen = false;
  bool _agentSheetOpen = false;
  BuildContext? _sheetContext;

  @override
  void initState() {
    super.initState();
    _agent = AgentController(
      onUiCommands: _handleUiCommands,
      onPrefillForm: _handlePrefillForm,
      onActionCompleted: _handleActionCompleted,
      languageProvider: () => _appState?.currentLanguage ?? 'en',
    );
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final app = AppStateProvider.of(context);
    _appState = app;
    if (!app.isLoggedIn && _wasLoggedIn) {
      _wasLoggedIn = false;
      AgentFormBridge.instance.clear('crop');
      AgentFormBridge.instance.clear('field');
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) {
          _agent.resetConversation();
        }
      });
    } else if (app.isLoggedIn) {
      _wasLoggedIn = true;
    }
  }

  @override
  void dispose() {
    _agent.dispose();
    super.dispose();
  }

  void _onSelectTab(int index) {
    if (_currentTabIndex == index) return;
    setState(() {
      _currentTabIndex = index;
      _isSwitchingTab = true;
    });
    Future.delayed(const Duration(milliseconds: 220), () {
      if (mounted) {
        setState(() {
          _isSwitchingTab = false;
        });
      }
    });
  }

  // -------------------------------------------------------------------------
  // Agent -> App UI command handling
  // -------------------------------------------------------------------------

  Future<void> _handleUiCommands(List<Map<String, dynamic>> commands) async {
    if (!mounted) return;
    // If the conversation is open in the modal sheet, close it before acting.
    if (_agentSheetOpen && _sheetContext != null) {
      final sheetNav = Navigator.of(_sheetContext!);
      _sheetContext = null;
      _agentSheetOpen = false;
      if (sheetNav.canPop()) sheetNav.pop();
    }

    for (final cmd in commands) {
      final type = (cmd['type'] ?? '').toString();
      if (type != 'navigate') continue;
      final route = (cmd['route'] ?? '').toString();
      final paramsRaw = cmd['params'];
      final params = paramsRaw is Map
          ? Map<String, dynamic>.from(paramsRaw)
          : <String, dynamic>{};
      await _handleNavigation(route, params);
    }
  }

  Future<void> _handleNavigation(
    String route,
    Map<String, dynamic> params,
  ) async {
    if (!mounted) return;
    final app = _appState;
    if (app == null) return;

    switch (route) {
      case 'home':
        _onSelectTab(_tabHome);
        return;
      case 'voice':
        _onSelectTab(_tabVoice);
        return;
      case 'suggestions':
        _onSelectTab(_tabSuggestions);
        return;
      case 'profile':
        _onSelectTab(_tabProfile);
        return;
      case 'fields':
        _onSelectTab(_tabFields);
        final fieldId = params['field_id']?.toString();
        final openSoil = params['open_soil_upload'] == true;

        if (fieldId != null && fieldId.isNotEmpty) {
          var field = _findField(app, fieldId);
          if (field == null) {
            await app.refreshFields(silent: true);
            if (!mounted) return;
            field = _findField(app, fieldId);
          }
          if (field != null) {
            if (openSoil) {
              await _pushSoilUpload(field.id, field.name);
            } else {
              await _pushFieldOverview(app, field.id);
            }
            return;
          }
        }
        if (openSoil) {
          if (app.fields.isEmpty) {
            await app.refreshFields(silent: true);
            if (!mounted) return;
          }
          if (app.fields.isNotEmpty) {
            final field = app.fields.first;
            await _pushSoilUpload(field.id, field.name);
          } else {
            _snack('Add a field first, then upload a soil health card.');
          }
        }
        return;
      default:
        return;
    }
  }

  CropField? _findField(AppState app, String fieldId) {
    for (final f in app.fields) {
      if (f.id == fieldId) return f;
    }
    return null;
  }

  Future<void> _pushFieldOverview(AppState app, String fieldId) async {
    final field = _findField(app, fieldId);
    if (field == null) return;
    final farmFields = app.fields.map(FarmField.fromCropField).toList();
    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => FieldOverviewScreen(
          field: FarmField.fromCropField(field),
          fields: farmFields,
        ),
      ),
    );
  }

  Future<void> _pushSoilUpload(String fieldId, String fieldName) async {
    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => SoilHealthCardUploadScreen(
          fieldId: fieldId,
          fieldName: fieldName,
        ),
      ),
    );
  }

  void _handlePrefillForm(String form) {
    if (!mounted) return;
    if (_agentSheetOpen && _sheetContext != null) {
      final sheetNav = Navigator.of(_sheetContext!);
      _sheetContext = null;
      _agentSheetOpen = false;
      if (sheetNav.canPop()) sheetNav.pop();
    }
    if (_formRouteOpen) return;
    final app = _appState;
    if (app == null) return;

    if (form == 'crop') {
      _formRouteOpen = true;
      Navigator.push(
        context,
        MaterialPageRoute(builder: (_) => const CropFormScreen()),
      ).whenComplete(() {
        _formRouteOpen = false;
      });
    } else if (form == 'field') {
      _formRouteOpen = true;
      final farmFields = app.fields.map(FarmField.fromCropField).toList();
      Navigator.push(
        context,
        MaterialPageRoute(
          builder: (_) => AddFieldScreen(
            fields: farmFields,
            defaultFid: app.currentFid,
            defaultUserName: app.currentProfile?.name ?? 'Farmer',
          ),
        ),
      ).whenComplete(() {
        _formRouteOpen = false;
      });
    }
  }

  Future<void> _handleActionCompleted() async {
    final app = _appState;
    if (app == null) return;
    await app.refreshAll();
  }

  void _snack(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
  }

  void _openAgentSheet() {
    if (_agentSheetOpen) return;
    _agentSheetOpen = true;
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (sheetCtx) {
        _sheetContext = sheetCtx;
        return FractionallySizedBox(
          heightFactor: 0.88,
          child: ClipRRect(
            borderRadius: const BorderRadius.vertical(top: Radius.circular(20)),
            child: AgentScreen(controller: _agent),
          ),
        );
      },
    ).whenComplete(() {
      _sheetContext = null;
      _agentSheetOpen = false;
    });
  }

  Widget _activeContent(AppState appState) {
    switch (_currentTabIndex) {
      case _tabHome:
        return HomeOverviewScreen(
          onSelectTab: _onSelectTab,
          onOpenField: (fieldId) => _pushFieldOverview(appState, fieldId),
        );
      case _tabFields:
        return const FieldsScreen();
      case _tabVoice:
        return AgentScreen(controller: _agent);
      case _tabSuggestions:
        return const SuggestionsScreen();
      case _tabProfile:
        return const ProfileScreen();
      default:
        return const SizedBox.shrink();
    }
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final width = MediaQuery.of(context).size.width;
    final isDesktop = width > 768;

    // Check Authentication
    if (!appState.isLoggedIn) {
      return const AuthScreen();
    }

    if (appState.currentRole == 'ADMIN') {
      return const AdminScreen();
    }
    if (appState.currentRole == 'OPERATOR') {
      return const OperatorScreen();
    }

    final isFarmer = appState.currentRole == 'FARMER';
    final activeContent = _activeContent(appState);

    return Scaffold(
      appBar: null,
      extendBody: true,
      floatingActionButton: (isFarmer && _currentTabIndex != _tabVoice)
          ? FloatingActionButton.extended(
              heroTag: 'agent_fab',
              onPressed: _openAgentSheet,
              backgroundColor: AppBlueColors.primaryBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.mic_none_rounded),
              label: const Text('Ask AI'),
              tooltip: 'Open Voice AI assistant',
            )
          : null,
      body: SafeArea(
        bottom: false,
        child: Row(
          children: [
            // Responsive Sidebar Navigation for Desktop (Blue Theme)
            if (isDesktop && isFarmer)
              NavigationRail(
                selectedIndex: _currentTabIndex,
                indicatorColor: AppBlueColors.softBlueSurface,
                selectedIconTheme: const IconThemeData(
                  color: AppBlueColors.primaryBlue,
                ),
                selectedLabelTextStyle: const TextStyle(
                  color: AppBlueColors.primaryBlue,
                  fontWeight: FontWeight.bold,
                ),
                onDestinationSelected: _onSelectTab,
                extended: width > 1000,
                leading: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Row(
                    children: [
                      const Icon(
                        Icons.psychology_outlined,
                        color: AppBlueColors.primaryBlue,
                        size: 28,
                      ),
                      if (width > 1000) ...[
                        const SizedBox(width: 10),
                        const Text(
                          'Agrivyaan',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 18,
                            color: AppBlueColors.primaryBlue,
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
                destinations: [
                  NavigationRailDestination(
                    icon: const Icon(Icons.home_outlined),
                    selectedIcon: const Icon(Icons.home),
                    label: Text(appState.translate('home')),
                  ),
                  NavigationRailDestination(
                    icon: const Icon(Icons.landscape_outlined),
                    selectedIcon: const Icon(Icons.landscape),
                    label: Text(appState.translate('fields')),
                  ),
                  const NavigationRailDestination(
                    icon: Icon(Icons.mic_none_rounded),
                    selectedIcon: Icon(Icons.mic_rounded),
                    label: Text('Voice AI'),
                  ),
                  const NavigationRailDestination(
                    icon: Icon(Icons.lightbulb_outline),
                    selectedIcon: Icon(Icons.lightbulb),
                    label: Text('Suggestions'),
                  ),
                  NavigationRailDestination(
                    icon: const Icon(Icons.person_outline),
                    selectedIcon: const Icon(Icons.person),
                    label: Text(appState.translate('profile')),
                  ),
                ],
              ),

            // Primary content area with top thin blue progress loader during transitions
            Expanded(
              child: Stack(
                children: [
                  Positioned.fill(child: activeContent),
                  if (_isSwitchingTab)
                    const Positioned(
                      top: 0,
                      left: 0,
                      right: 0,
                      child: LinearProgressIndicator(
                        minHeight: 3,
                        backgroundColor: AppBlueColors.softBlueSurface,
                        valueColor: AlwaysStoppedAnimation<Color>(
                          AppBlueColors.primaryBlue,
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: (!isDesktop && isFarmer)
          ? SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(12, 0, 12, 10),
                child: Container(
                  height: 66,
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(36),
                    boxShadow: [
                      BoxShadow(
                        color: AppBlueColors.darkBlue.withValues(alpha: 0.10),
                        blurRadius: 20,
                        offset: const Offset(0, 8),
                      ),
                    ],
                  ),
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(36),
                    child: BackdropFilter(
                      filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6),
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.88),
                          borderRadius: BorderRadius.circular(36),
                          border: Border.all(
                            color: Colors.white.withValues(alpha: 0.85),
                            width: 1.5,
                          ),
                        ),
                        child: Row(
                          children: [
                            _buildBottomNavItem(
                              _tabHome,
                              Icons.home_outlined,
                              Icons.home_rounded,
                              'Home',
                            ),
                            _buildBottomNavItem(
                              _tabFields,
                              Icons.eco_outlined,
                              Icons.eco_rounded,
                              'Fields',
                            ),
                            _buildBottomNavItem(
                              _tabVoice,
                              Icons.mic_none_rounded,
                              Icons.mic_rounded,
                              'Voice AI',
                            ),
                            _buildBottomNavItem(
                              _tabSuggestions,
                              Icons.lightbulb_outline,
                              Icons.lightbulb_rounded,
                              'Tips',
                            ),
                            _buildBottomNavItem(
                              _tabProfile,
                              Icons.person_outline,
                              Icons.person_rounded,
                              'Profile',
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            )
          : null,
    );
  }

  Widget _buildBottomNavItem(
    int index,
    IconData icon,
    IconData activeIcon,
    String label,
  ) {
    final isSelected = _currentTabIndex == index;
    const activeColor = AppBlueColors.primaryBlue;

    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(28),
        onTap: () => _onSelectTab(index),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 8),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(
                isSelected ? activeIcon : icon,
                color: isSelected ? activeColor : Colors.grey.shade600,
                size: 22,
              ),
              const SizedBox(height: 3),
              Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 10.5,
                  fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                  color: isSelected ? activeColor : Colors.grey.shade600,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
