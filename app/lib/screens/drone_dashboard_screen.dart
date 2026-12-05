import 'package:flutter/material.dart';
import '../models/drone_type.dart';
import '../widgets/dashboard/drone_3d_showcase.dart';
import '../widgets/dashboard/drone_info_card.dart';
import '../widgets/dashboard/drone_type_selector.dart';
import '../widgets/dashboard/glass_container.dart';
import '../widgets/dashboard/sky_background.dart';
import 'scans_screen.dart';

class DroneDashboardScreen extends StatefulWidget {
  final VoidCallback? onBackPressed;
  final ValueChanged<Widget>? onPushScreen;

  const DroneDashboardScreen({
    super.key,
    this.onBackPressed,
    this.onPushScreen,
  });

  @override
  State<DroneDashboardScreen> createState() => _DroneDashboardScreenState();
}

class _DroneDashboardScreenState extends State<DroneDashboardScreen> {
  DroneCategory _selectedCategory = DroneCategory.survey;
  bool _scanEnabled = true;
  bool _sprayEnabled = true;

  void _onBookService() {
    const target = ScansScreen();
    if (widget.onPushScreen != null) {
      widget.onPushScreen!(target);
    } else {
      Navigator.push(
        context,
        MaterialPageRoute(builder: (_) => target),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final droneInfo = DroneTypeInfo.fromCategory(_selectedCategory);

    return Scaffold(
      backgroundColor: Colors.white,
      body: SkyBackground(
        child: SafeArea(
          bottom: false,
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 110),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                _buildTopNav(context),
                const SizedBox(height: 18),
                const Text(
                  'Select Drone Type',
                  style: TextStyle(
                    fontSize: 28,
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF191B24),
                    letterSpacing: -0.4,
                    height: 1.18,
                  ),
                ),
                const SizedBox(height: 4),
                const Text(
                  'Choose the right drone for your farm',
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w400,
                    color: Color(0xFF434655),
                  ),
                ),
                const SizedBox(height: 14),
                DroneTypeSelector(
                  selectedCategory: _selectedCategory,
                  onSelected: (category) {
                    setState(() => _selectedCategory = category);
                  },
                ),
                const SizedBox(height: 16),
                Drone3DShowcase(
                  selectedCategory: _selectedCategory,
                  scanEnabled: _scanEnabled,
                  sprayEnabled: _sprayEnabled,
                  onToggleEffect: () {
                    setState(() {
                      if (_selectedCategory == DroneCategory.survey) {
                        _scanEnabled = !_scanEnabled;
                      } else {
                        _sprayEnabled = !_sprayEnabled;
                      }
                    });
                  },
                ),
                const SizedBox(height: 16),
                DroneInfoCard(droneInfo: droneInfo),
                const SizedBox(height: 18),
                _buildPrimaryCta(),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildTopNav(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        _CircleGlassIconButton(
          icon: Icons.arrow_back_rounded,
          onTap: () {
            if (widget.onBackPressed != null) {
              widget.onBackPressed!();
            } else if (Navigator.canPop(context)) {
              Navigator.pop(context);
            }
          },
        ),
        Column(
          children: [
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(
                  Icons.eco_rounded,
                  size: 22,
                  color: const Color(0xFF14532D),
                ),
                const SizedBox(width: 6),
                const Text(
                  'AgriVyaan',
                  style: TextStyle(
                    fontSize: 21,
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF191B24),
                    letterSpacing: -0.3,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 1),
            const Text(
              'Smart Drones. Smarter Farming.',
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w400,
                color: Color(0xFF434655),
              ),
            ),
          ],
        ),
        _CircleGlassIconButton(
          icon: Icons.notifications_none_rounded,
          onTap: () {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(
                content: Text('No new notifications'),
                behavior: SnackBarBehavior.floating,
              ),
            );
          },
        ),
      ],
    );
  }

  Widget _buildPrimaryCta() {
    return GestureDetector(
      onTap: _onBookService,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 24),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(999),
          gradient: const LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [Color(0xFF0057E7), Color(0xFF0042B3)],
          ),
          boxShadow: [
            BoxShadow(
              color: const Color(0xFF0057E7).withValues(alpha: 0.32),
              blurRadius: 16,
              offset: const Offset(0, 6),
            ),
          ],
        ),
        child: const Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(
              'Next: Book Service',
              style: TextStyle(
                fontSize: 15.5,
                fontWeight: FontWeight.w600,
                color: Colors.white,
              ),
            ),
            SizedBox(width: 8),
            Icon(
              Icons.arrow_forward_rounded,
              size: 20,
              color: Colors.white,
            ),
          ],
        ),
      ),
    );
  }
}

class _CircleGlassIconButton extends StatelessWidget {
  final IconData icon;
  final VoidCallback onTap;

  const _CircleGlassIconButton({
    required this.icon,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: GlassContainer(
        borderRadius: 999,
        padding: const EdgeInsets.all(10),
        backgroundColor: Colors.white.withValues(alpha: 0.68),
        child: Icon(
          icon,
          size: 20,
          color: const Color(0xFF191B24),
        ),
      ),
    );
  }
}
