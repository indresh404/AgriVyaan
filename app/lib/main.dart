import 'dart:async';
import 'dart:io';
import 'dart:ui';

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';

import 'services/supabase_service.dart';
import 'services/app_state.dart';
import 'services/app_shell_controller.dart';
import 'services/sarvam_service.dart';
import 'screens/auth_screen.dart';
import 'screens/add_crop_screen.dart';
import 'screens/crop_health_screen.dart';
import 'screens/chat_screen.dart';
import 'screens/admin_screen.dart';
import 'screens/operator_screen.dart';
import 'screens/profile_screen.dart';
import 'screens/drone_dashboard_screen.dart';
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
    await dotenv.load(fileName: ".env.example");
  }
  try {
    await SupabaseService.initialize();
  } catch (e) {
    debugPrint("Supabase initialization error: $e");
  }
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

    // A new registration, OTP login, or demo login gets the same one-time
    // splash before the dashboard is revealed.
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
  int _currentTabIndex = 0;
  bool _isSwitchingTab = false;
  bool _handlingExternalTab = false;

  @override
  void initState() {
    super.initState();
    AppShellController.tabIndex.addListener(_onExternalTabChange);
  }

  static final AudioPlayer _navAudioPlayer = AudioPlayer();
  static const MethodChannel _screenChannel =
      MethodChannel('com.example.app/screen');

  @override
  void dispose() {
    AppShellController.tabIndex.removeListener(_onExternalTabChange);
    super.dispose();
  }

  Future<void> _speakPostNavForNonCropTab(int index) async {
    if (index == 2) return; // Handled by CropHealthScreen with live field data.
    final customMsg = AppShellController.consumePostNavExplain(index);
    if (customMsg == null || !mounted) return;
    final appState = AppStateProvider.of(context);
    final lang = appState.currentLanguage;
    final text = customMsg.isNotEmpty
        ? customMsg
        : switch (index) {
            0 => 'Showing Home dashboard.',
            1 => 'Add Crop is open. Tap Add New Crop to enter your crop details.',
            3 => 'Profile screen is open.',
            _ => '',
          };
    if (text.isEmpty) return;
    debugPrint('[NAV] Destination ready (tab=$index) -> Speech requested');
    try {
      await _navAudioPlayer.stop();
      if (!SarvamService.isTemporarilyUnavailable) {
        final sarvam = SarvamService();
        final spoken = lang == 'en'
            ? text
            : await sarvam
                .translateText(
                  text: text,
                  sourceLang: 'en',
                  targetLang: lang,
                )
                .timeout(const Duration(seconds: 4));
        final audio = await sarvam
            .textToSpeech(text: spoken, languageCode: lang)
            .timeout(const Duration(seconds: 4));
        if (audio != null && audio.isNotEmpty && mounted) {
          await _navAudioPlayer.setVolume(1.0);
          final tempFile = File(
            '${Directory.systemTemp.path}/agrivyaan_shell_tts.wav',
          );
          await tempFile.writeAsBytes(audio, flush: true);
          await _navAudioPlayer.play(DeviceFileSource(tempFile.path));
          debugPrint('[TTS] Post-nav speech started (tab=$index)');
          return;
        }
      }
    } catch (e) {
      debugPrint('[TTS] Post-nav Sarvam TTS failed ($e), trying native');
    }
    try {
      await _screenChannel.invokeMethod<bool>('speakText', {
        'text': text,
        'language': lang,
      });
    } catch (_) {}
  }

  void _onExternalTabChange() {
    if (_handlingExternalTab) return;
    final requested = AppShellController.tabIndex.value;
    if (!mounted) return;
    if (requested == _currentTabIndex) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) unawaited(_speakPostNavForNonCropTab(requested));
      });
      return;
    }
    _handlingExternalTab = true;
    _onSelectTab(requested);
    _handlingExternalTab = false;
  }

  void _onSelectTab(int index) {
    if (!_handlingExternalTab && AppShellController.tabIndex.value != index) {
      _handlingExternalTab = true;
      AppShellController.tabIndex.value = index;
      _handlingExternalTab = false;
    }
    if (_currentTabIndex == index) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) unawaited(_speakPostNavForNonCropTab(index));
      });
      return;
    }
    setState(() {
      _currentTabIndex = index;
      _isSwitchingTab = true;
    });
    Future.delayed(const Duration(milliseconds: 220), () {
      if (mounted) {
        setState(() {
          _isSwitchingTab = false;
        });
        unawaited(_speakPostNavForNonCropTab(index));
      }
    });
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

    // Determine content based on Active Role
    Widget activeContent = const SizedBox();
    if (appState.currentRole == 'ADMIN') {
      activeContent = const AdminScreen();
    } else if (appState.currentRole == 'OPERATOR') {
      activeContent = const OperatorScreen();
    } else {
      // Farmer Mode
      switch (_currentTabIndex) {
        case 0:
          activeContent = DroneDashboardScreen(
            onPushScreen: (screen) {
              if (screen is ChatScreen) {
                Navigator.of(context).push(
                  ChatScreen.route(prefilledPrompt: screen.prefilledPrompt),
                );
              } else {
                Navigator.push(
                  context,
                  MaterialPageRoute(builder: (context) => screen),
                );
              }
            },
          );
          break;
        case 1:
          activeContent = const AddCropScreen();
          break;
        case 2:
          activeContent = const CropHealthScreen();
          break;
        case 3:
          activeContent = const ProfileScreen();
          break;
      }
    }

    return Scaffold(
      appBar: null,
      extendBody: true,
      body: SafeArea(
        bottom: false,
        child: Row(
          children: [
            // Responsive Sidebar Navigation for Desktop (Blue Theme)
            if (isDesktop && appState.currentRole == 'FARMER')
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
                onDestinationSelected: (idx) => _onSelectTab(idx),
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
                    icon: const Icon(Icons.eco_outlined),
                    selectedIcon: const Icon(Icons.eco),
                    label: Text(appState.translate('add_crop')),
                  ),
                  NavigationRailDestination(
                    icon: const Icon(Icons.spa_outlined),
                    selectedIcon: const Icon(Icons.spa),
                    label: Text(appState.translate('crop')),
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
                  if (appState.currentRole == 'FARMER')
                    Positioned(
                      right: 16,
                      bottom: isDesktop ? 24 : 104,
                      child: ValueListenableBuilder<bool>(
                        valueListenable: AppShellController.aiOverlayVisible,
                        builder: (context, visible, _) {
                          if (!visible) return const SizedBox.shrink();
                          return ValueListenableBuilder<String?>(
                            valueListenable: AppShellController.aiOverlayMessage,
                            builder: (context, message, __) {
                              return _AiLiveFloatingButton(
                                message: message ?? 'AI assistant is active',
                                onTap: () {
                                  Navigator.of(context).push(ChatScreen.route());
                                },
                                onClose: AppShellController.hideAiOverlay,
                              );
                            },
                          );
                        },
                      ),
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: (!isDesktop && appState.currentRole == 'FARMER')
          ? SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 14),
                child: Stack(
                  clipBehavior: Clip.none,
                  alignment: Alignment.center,
                  children: [
                    // Frosted White Glassmorphism Capsule
                    Container(
                      height: 68,
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(40),
                        boxShadow: [
                          BoxShadow(
                            color: AppBlueColors.darkBlue.withValues(
                              alpha: 0.10,
                            ),
                            blurRadius: 20,
                            offset: const Offset(0, 8),
                          ),
                        ],
                      ),
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(40),
                        child: BackdropFilter(
                          filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10),
                            decoration: BoxDecoration(
                              color: Colors.white.withValues(alpha: 0.85),
                              borderRadius: BorderRadius.circular(40),
                              border: Border.all(
                                color: Colors.white.withValues(alpha: 0.85),
                                width: 1.5,
                              ),
                            ),
                            child: Row(
                              children: [
                                _buildBottomNavItem(
                                  context,
                                  appState,
                                  0,
                                  Icons.home_outlined,
                                  Icons.home_rounded,
                                  appState.translate('home'),
                                ),
                                _buildBottomNavItem(
                                  context,
                                  appState,
                                  1,
                                  Icons.eco_outlined,
                                  Icons.eco_rounded,
                                  appState.translate('add_crop'),
                                ),
                                // Center spacer so items distribute evenly around the mic button
                                const SizedBox(width: 66),
                                _buildBottomNavItem(
                                  context,
                                  appState,
                                  2,
                                  Icons.spa_outlined,
                                  Icons.spa_rounded,
                                  appState.translate('crop'),
                                ),
                                _buildBottomNavItem(
                                  context,
                                  appState,
                                  3,
                                  Icons.person_outline,
                                  Icons.person_rounded,
                                  appState.translate('profile'),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),

                    // Floating Royal Blue Mic Button
                    Positioned(
                      top: -10,
                      child: Container(
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          gradient: const LinearGradient(
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                            colors: [
                              AppBlueColors.primaryBlue,
                              AppBlueColors.darkBlue,
                            ],
                          ),
                          border: Border.all(color: Colors.white, width: 3),
                          boxShadow: [
                            BoxShadow(
                              color: AppBlueColors.primaryBlue.withValues(
                                alpha: 0.40,
                              ),
                              blurRadius: 16,
                              offset: const Offset(0, 6),
                            ),
                          ],
                        ),
                        child: Material(
                          color: Colors.transparent,
                          shape: const CircleBorder(),
                          child: InkWell(
                            customBorder: const CircleBorder(),
                            onTap: () =>
                                Navigator.of(context).push(ChatScreen.route()),
                            child: const Padding(
                              padding: EdgeInsets.all(15),
                              child: Icon(
                                Icons.volume_up_rounded,
                                color: Colors.white,
                                size: 28,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            )
          : null,
    );
  }
  Widget _buildBottomNavItem(
    BuildContext context,
    AppState appState,
    int index,
    IconData icon,
    IconData activeIcon,
    String label, {
    Color? color,
  }) {
    final isSelected = _currentTabIndex == index;
    final activeColor = color ?? AppBlueColors.primaryBlue;

    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(30),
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


class _AiLiveFloatingButton extends StatelessWidget {
  final String message;
  final VoidCallback onTap;
  final VoidCallback onClose;

  const _AiLiveFloatingButton({
    required this.message,
    required this.onTap,
    required this.onClose,
  });

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.transparent,
      child: Container(
        constraints: const BoxConstraints(maxWidth: 280),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
        decoration: BoxDecoration(
          color: const Color(0xFF0B1F3A).withValues(alpha: 0.94),
          borderRadius: BorderRadius.circular(22),
          border: Border.all(color: Colors.white.withValues(alpha: 0.18)),
          boxShadow: [
            BoxShadow(
              color: AppBlueColors.primaryBlue.withValues(alpha: 0.28),
              blurRadius: 18,
              offset: const Offset(0, 8),
            ),
          ],
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Flexible(
              child: InkWell(
                onTap: onTap,
                borderRadius: BorderRadius.circular(18),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 38,
                      height: 38,
                      decoration: const BoxDecoration(
                        shape: BoxShape.circle,
                        gradient: LinearGradient(
                          colors: [Color(0xFF60A5FA), Color(0xFF2563EB)],
                        ),
                      ),
                      child: const Icon(
                        Icons.graphic_eq_rounded,
                        color: Colors.white,
                        size: 20,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Flexible(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 170),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'AgriVyaan AI Live',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: TextStyle(
                                color: Colors.white,
                                fontSize: 11.5,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              message,
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                color: Color(0xFFBFDBFE),
                                fontSize: 10.5,
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(width: 4),
            IconButton(
              visualDensity: VisualDensity.compact,
              padding: EdgeInsets.zero,
              constraints: const BoxConstraints(minWidth: 30, minHeight: 30),
              onPressed: onClose,
              icon: const Icon(
                Icons.close_rounded,
                color: Colors.white70,
                size: 18,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _FloatingAiVoiceCircle extends StatelessWidget {
  final VoidCallback onTap;
  final VoidCallback onCancel;

  const _FloatingAiVoiceCircle({
    required this.onTap,
    required this.onCancel,
  });

  @override
  Widget build(BuildContext context) {
    return Stack(
      clipBehavior: Clip.none,
      children: [
        GestureDetector(
          onTap: onTap,
          child: Container(
            width: 58,
            height: 58,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: const LinearGradient(
                colors: [Color(0xFF1D4ED8), Color(0xFF3B82F6)],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              boxShadow: [
                BoxShadow(
                  color: const Color(0xFF3B82F6).withValues(alpha: 0.45),
                  blurRadius: 16,
                  spreadRadius: 2,
                ),
              ],
              border: Border.all(
                color: Colors.white.withValues(alpha: 0.65),
                width: 2,
              ),
            ),
            child: const Icon(
              Icons.graphic_eq_rounded,
              color: Colors.white,
              size: 28,
            ),
          ),
        ),
        Positioned(
          top: -6,
          right: -6,
          child: GestureDetector(
            onTap: onCancel,
            child: Container(
              width: 22,
              height: 22,
              decoration: BoxDecoration(
                color: const Color(0xFF0F172A),
                shape: BoxShape.circle,
                border: Border.all(color: Colors.white, width: 1.5),
              ),
              child: const Icon(
                Icons.close_rounded,
                color: Colors.white,
                size: 13,
              ),
            ),
          ),
        ),
      ],
    );
  }
}

