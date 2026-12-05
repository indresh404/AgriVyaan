import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';
import 'services/supabase_service.dart';
import 'models/models.dart';
import 'services/app_state.dart';
import 'screens/auth_screen.dart';
import 'screens/home_screen.dart';
import 'screens/fields_screen.dart';
import 'screens/scans_screen.dart';
import 'screens/reports_screen.dart';
import 'screens/tools_screen.dart';
import 'screens/library_screen.dart';
import 'screens/chat_screen.dart';
import 'screens/admin_screen.dart';
import 'screens/operator_screen.dart';
import 'screens/profile_screen.dart';
import 'screens/weather_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/drone_dashboard_screen.dart';
import 'utils/app_theme.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    await dotenv.load(fileName: ".env");
  } catch (e) {
    debugPrint("Could not load .env file: $e");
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
    return AppStateProvider(
      notifier: AppState(),
      child: MaterialApp(
        title: 'Agrivyaan',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.theme,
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
    return const Scaffold(
      backgroundColor: Colors.white,
      body: SizedBox.expand(
        child: Image(
          image: AssetImage('assets/splash_screen.gif'),
          fit: BoxFit.cover,
        ),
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
              Navigator.push(
                context,
                MaterialPageRoute(builder: (context) => screen),
              );
            },
          );
          break;
        case 1:
          activeContent = const FieldsScreen();
          break;
        case 2:
          activeContent = const ReportsScreen();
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
            // Responsive Sidebar Navigation for Desktop
            if (isDesktop && appState.currentRole == 'FARMER')
              NavigationRail(
                selectedIndex: _currentTabIndex,
                onDestinationSelected: (idx) {
                  if (idx == 2) {
                    _showActionSelectionModal(context, appState);
                  } else {
                    setState(() {
                      _currentTabIndex = idx;
                    });
                  }
                },
                extended: width > 1000,
                leading: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Row(
                    children: [
                      Icon(
                        Icons.psychology_outlined,
                        color: AppTheme.primaryGreen,
                        size: 28,
                      ),
                      if (width > 1000) ...[
                        const SizedBox(width: 10),
                        const Text(
                          'Agrivyaan',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 18,
                            color: AppTheme.primaryGreen,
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
                  NavigationRailDestination(
                    icon: const Icon(
                      Icons.add_circle_outline,
                      color: AppTheme.primaryGreen,
                    ),
                    selectedIcon: const Icon(
                      Icons.add_circle,
                      color: AppTheme.primaryGreen,
                    ),
                    label: Text(appState.translate('add_field')),
                  ),
                  NavigationRailDestination(
                    icon: const Icon(Icons.assessment_outlined),
                    selectedIcon: const Icon(Icons.assessment),
                    label: Text(appState.translate('reports')),
                  ),
                  NavigationRailDestination(
                    icon: const Icon(Icons.person_outline),
                    selectedIcon: const Icon(Icons.person),
                    label: Text(appState.translate('profile')),
                  ),
                ],
              ),

            // Primary content area
            Expanded(
              child: activeContent,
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
                            color: Colors.black.withOpacity(0.08),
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
                              color: Colors.white.withOpacity(0.82),
                              borderRadius: BorderRadius.circular(40),
                              border: Border.all(
                                color: Colors.white.withOpacity(0.75),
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
                                  'Home',
                                ),
                                _buildBottomNavItem(
                                  context,
                                  appState,
                                  1,
                                  Icons.eco_outlined,
                                  Icons.eco_rounded,
                                  'My Fields',
                                ),
                                // Center spacer so items distribute evenly around the mic button
                                const SizedBox(width: 66),
                                _buildBottomNavItem(
                                  context,
                                  appState,
                                  2,
                                  Icons.history_outlined,
                                  Icons.history_rounded,
                                  'History',
                                ),
                                _buildBottomNavItem(
                                  context,
                                  appState,
                                  3,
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

                    // Floating Green Mic Button
                    Positioned(
                      top: -8,
                      child: Container(
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          boxShadow: [
                            BoxShadow(
                              color: AppTheme.primaryGreen.withOpacity(0.35),
                              blurRadius: 14,
                              offset: const Offset(0, 6),
                            ),
                          ],
                        ),
                        child: Material(
                          color: AppTheme.primaryGreen,
                          shape: const CircleBorder(
                            side: BorderSide(color: Colors.white, width: 3),
                          ),
                          child: InkWell(
                            customBorder: const CircleBorder(),
                            onTap: () => Navigator.push(
                              context,
                              MaterialPageRoute(
                                builder: (_) => const ChatScreen(),
                              ),
                            ),
                            child: const Padding(
                              padding: EdgeInsets.all(15),
                              child: Icon(
                                Icons.mic_rounded,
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
    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(30),
        onTap: () {
          setState(() {
            _currentTabIndex = index;
          });
        },
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 8),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(
                isSelected ? activeIcon : icon,
                color: isSelected
                    ? (color ?? AppTheme.primaryGreen)
                    : Colors.grey.shade600,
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
                  color: isSelected
                      ? AppTheme.primaryGreen
                      : Colors.grey.shade600,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  void _showActionSelectionModal(BuildContext context, AppState appState) {
    showModalBottomSheet(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (context) {
        return Padding(
          padding: const EdgeInsets.symmetric(vertical: 24, horizontal: 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 40,
                height: 4,
                decoration: BoxDecoration(
                  color: Colors.grey.shade300,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
              const SizedBox(height: 20),
              Text(
                appState.translate('add_field'),
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  fontSize: 18,
                ),
              ),
              const SizedBox(height: 20),
              ListTile(
                leading: Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: AppTheme.primaryGreenSurface,
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(
                    Icons.landscape,
                    color: AppTheme.primaryGreen,
                  ),
                ),
                title: const Text(
                  'Register New Field',
                  style: TextStyle(fontWeight: FontWeight.bold),
                ),
                subtitle: const Text(
                  'Add a new field, crop, and location details',
                ),
                onTap: () {
                  Navigator.pop(context);
                  FieldsScreen.showAddFieldDialog(context, appState);
                },
              ),
              const Divider(height: 1),
              ListTile(
                leading: Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: Colors.purple.shade50,
                    shape: BoxShape.circle,
                  ),
                  child: Icon(
                    Icons.flight_takeoff,
                    color: Colors.purple.shade700,
                  ),
                ),
                title: const Text(
                  'Book Drone Scan',
                  style: TextStyle(fontWeight: FontWeight.bold),
                ),
                subtitle: const Text(
                  'Schedule crop health or soil moisture drone scan',
                ),
                onTap: () {
                  Navigator.pop(context);
                  ScansScreen.showRequestScanModal(context, appState);
                },
              ),
            ],
          ),
        );
      },
    );
  }
}