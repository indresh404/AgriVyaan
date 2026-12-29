import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart';

import '../models/drone_type.dart';
import '../models/models.dart';
import '../services/app_shell_controller.dart';
import '../services/app_state.dart';
import '../widgets/dashboard/drone_3d_showcase.dart';
import '../widgets/dashboard/drone_info_card.dart';
import '../widgets/dashboard/drone_type_selector.dart';
import 'scans_screen.dart';
import '../widgets/ai_highlight_anchor.dart';
import 'soil_health_card_screen.dart';
import 'soil_health_card_upload_screen.dart';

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
  int _slideDirection = 1;
  String? _selectedSoilFieldId;

  @override
  void initState() {
    super.initState();
    AppShellController.pendingOpenDroneBookingModal.addListener(
      _onPendingDroneBooking,
    );
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _onPendingDroneBooking();
    });
  }

  @override
  void dispose() {
    AppShellController.pendingOpenDroneBookingModal.removeListener(
      _onPendingDroneBooking,
    );
    super.dispose();
  }

  void _onPendingDroneBooking() {
    if (!mounted || !AppShellController.pendingOpenDroneBookingModal.value) {
      return;
    }
    AppShellController.pendingOpenDroneBookingModal.value = false;
    final fieldId = AppShellController.pendingDroneBookingFieldId.value;
    AppShellController.pendingDroneBookingFieldId.value = null;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final appState = AppStateProvider.of(context);
      ScansScreen.showRequestScanModal(
        context,
        appState,
        initialFieldId: fieldId,
      );
    });
  }

  // Harmonized palette tuned for sky-blue -> white atmospheric backgrounds
  static const _inkPrimary = Color(0xFF0B1F3A); // Crisp deep navy
  static const _inkSecondary = Color(0xFF3A5374); // Cool slate blue
  static const _brandBlue = Color(0xFF0A66FF);

  void _selectCategory(DroneCategory category, {int? explicitDirection}) {
    if (category == _selectedCategory) return;
    final categories = DroneCategory.values;
    final nextIndex = categories.indexOf(category);
    final currentIndex = categories.indexOf(_selectedCategory);

    HapticFeedback.selectionClick();
    setState(() {
      _slideDirection =
          explicitDirection ?? (nextIndex >= currentIndex ? 1 : -1);
      _selectedCategory = category;
    });
  }

  void _onBookService(AppState appState) {
    HapticFeedback.mediumImpact();
    ScansScreen.showRequestScanModal(context, appState);
  }

  void _pushScreen(Widget target) {
    if (widget.onPushScreen != null) {
      widget.onPushScreen!(target);
    } else {
      Navigator.push(context, MaterialPageRoute(builder: (_) => target));
    }
  }

  Future<void> _refreshDashboard() async {
    await Future<void>.delayed(const Duration(milliseconds: 450));
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final droneInfo = DroneTypeInfo.fromCategory(_selectedCategory);

    return AnnotatedRegion<SystemUiOverlayStyle>(
      // Ensures status bar icons are crisp dark navy over the sky-blue top
      value: SystemUiOverlayStyle.dark,
      child: Scaffold(
        backgroundColor: Colors.white,
        body: GestureDetector(
          behavior: HitTestBehavior.translucent,
          onHorizontalDragEnd: (details) {
            final velocity = details.primaryVelocity ?? 0;
            if (velocity.abs() < 220) return;
            final categories = DroneCategory.values;
            final current = categories.indexOf(_selectedCategory);
            final direction = velocity < 0 ? 1 : -1;
            final next =
                (current + direction + categories.length) % categories.length;
            _selectCategory(categories[next], explicitDirection: direction);
          },
          child: RefreshIndicator(
            color: _brandBlue,
            onRefresh: _refreshDashboard,
            child: SingleChildScrollView(
              physics: const AlwaysScrollableScrollPhysics(
                parent: ClampingScrollPhysics(),
              ),
              child: Stack(
                children: [
                  Positioned.fill(
                    child: DecoratedBox(
                      decoration: const BoxDecoration(
                        color: Colors.white,
                        image: DecorationImage(
                          image: AssetImage('assets/app_bg.png'),
                          alignment: Alignment.topCenter,
                          fit: BoxFit.fitWidth,
                        ),
                      ),
                      child: DecoratedBox(
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            begin: Alignment.topCenter,
                            end: Alignment.bottomCenter,
                            stops: const [0.0, 0.35, 0.75],
                            colors: [
                              Colors.white.withValues(alpha: 0.12),
                              Colors.white.withValues(alpha: 0.28),
                              Colors.white.withValues(alpha: 0.92),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                  SafeArea(
                    bottom: false,
                    child: Padding(
                      padding: const EdgeInsets.fromLTRB(18, 12, 18, 110),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          _buildTopNav(context),
                          const SizedBox(height: 20),

                          // Hero header with subtle depth for sky-blue contrast
                          Text(
                            'Choose your drone',
                            style: TextStyle(
                              fontSize: 29,
                              fontWeight: FontWeight.w800,
                              color: _inkPrimary,
                              letterSpacing: -0.6,
                              height: 1.15,
                              shadows: [
                                Shadow(
                                  color: Colors.white.withValues(alpha: 0.7),
                                  blurRadius: 12,
                                  offset: const Offset(0, 1),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: 6),

                          // Subtle glass pill hint for swipe affordance
                          Row(
                            children: [
                              Icon(
                                Icons.swipe_rounded,
                                size: 15,
                                color: _inkSecondary.withValues(alpha: 0.85),
                              ),
                              const SizedBox(width: 6),
                              const Text(
                                'Swipe left or right to switch modes',
                                style: TextStyle(
                                  fontSize: 13.5,
                                  fontWeight: FontWeight.w500,
                                  color: _inkSecondary,
                                  letterSpacing: -0.1,
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 16),

                          // Frosted glass segmented control
                          DroneTypeSelector(
                            selectedCategory: _selectedCategory,
                            onSelected: _selectCategory,
                          ),
                          const SizedBox(height: 16),

                          // Interactive 3D Showcase
                          Drone3DShowcase(
                            selectedCategory: _selectedCategory,
                            slideDirection: _slideDirection,
                          ),
                          const SizedBox(height: 16),

                          // Smoothly animated Info Card transition
                          AnimatedSwitcher(
                            duration: const Duration(milliseconds: 340),
                            switchInCurve: Curves.easeOutCubic,
                            switchOutCurve: Curves.easeInCubic,
                            transitionBuilder: (child, animation) {
                              final offsetTween = Tween<Offset>(
                                begin: Offset(_slideDirection * 0.06, 0),
                                end: Offset.zero,
                              );
                              return FadeTransition(
                                opacity: animation,
                                child: SlideTransition(
                                  position: offsetTween.animate(animation),
                                  child: child,
                                ),
                              );
                            },
                            child: KeyedSubtree(
                              key: ValueKey(_selectedCategory),
                              child: DroneInfoCard(droneInfo: droneInfo),
                            ),
                          ),
                          const SizedBox(height: 20),

                          _PrimaryGlassCta(
                            label: 'Book a drone service',
                            onTap: () => _onBookService(appState),
                          ),
                          const SizedBox(height: 18),
                          AiHighlightAnchor(
                            targetKey: 'dashboard_booking',
                            child: _DroneBookingProgressCard(
                              scans: appState.scans,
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
        ),
      ),
    );
  }

  Widget _buildTopNav(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Row(
          children: [
            Container(
              padding: const EdgeInsets.all(7),
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: 0.65),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: Colors.white.withValues(alpha: 0.85)),
              ),
              child: const Icon(Icons.eco_rounded, size: 21, color: _brandBlue),
            ),
            const SizedBox(width: 9),
            const Text(
              'AgriVyaan',
              style: TextStyle(
                fontSize: 24,
                fontWeight: FontWeight.w800,
                color: _inkPrimary,
                letterSpacing: -0.6,
              ),
            ),
          ],
        ),
        _CircleGlassIconButton(
          icon: Icons.notifications_none_rounded,
          iconColor: _inkPrimary,
          hasBadge: false,
          onTap: () {
            HapticFeedback.lightImpact();
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(
                content: const Text('No new notifications'),
                behavior: SnackBarBehavior.floating,
                backgroundColor: _inkPrimary,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
              ),
            );
          },
        ),
      ],
    );
  }

  Widget _buildSoilHealthCard(AppState appState) {
    if (appState.isLoadingAuth) {
      return Container(
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.94),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: _brandBlue.withValues(alpha: 0.18)),
        ),
        child: const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Loading soil records...',
              style: TextStyle(fontWeight: FontWeight.w700),
            ),
            SizedBox(height: 12),
            LinearProgressIndicator(color: _brandBlue),
          ],
        ),
      );
    }

    final fields = appState.fields;
    if (fields.isEmpty) {
      return Container(
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.94),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: _brandBlue.withValues(alpha: 0.18)),
        ),
        child: const Row(
          children: [
            Icon(Icons.science_outlined, color: _brandBlue, size: 28),
            SizedBox(width: 12),
            Expanded(
              child: Text(
                'Soil Health Card\nAdd a field in My Fields before uploading a soil report.',
                style: TextStyle(height: 1.4, fontWeight: FontWeight.w600),
              ),
            ),
          ],
        ),
      );
    }

    final matchingFields = fields.where(
      (field) => field.id == _selectedSoilFieldId,
    );
    final selectedField = matchingFields.isEmpty
        ? fields.first
        : matchingFields.first;
    final cards = appState.getCardsForField(selectedField.id);

    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.96),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: _brandBlue.withValues(alpha: 0.2)),
        boxShadow: [
          BoxShadow(
            color: _brandBlue.withValues(alpha: 0.08),
            blurRadius: 18,
            offset: const Offset(0, 7),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: const Color(0xFFEAF2FF),
                  borderRadius: BorderRadius.circular(13),
                ),
                child: const Icon(
                  Icons.science_outlined,
                  color: _brandBlue,
                  size: 23,
                ),
              ),
              const SizedBox(width: 12),
              const Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Soil Health Card',
                      style: TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.w800,
                        color: _inkPrimary,
                      ),
                    ),
                    SizedBox(height: 3),
                    Text(
                      'Keep your soil test results with this field.',
                      style: TextStyle(fontSize: 12, color: _inkSecondary),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          DropdownButtonFormField<String>(
            value: selectedField.id,
            decoration: InputDecoration(
              labelText: 'Choose field',
              filled: true,
              fillColor: const Color(0xFFF6F9FF),
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 12,
                vertical: 10,
              ),
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(12),
                borderSide: BorderSide.none,
              ),
            ),
            items: fields
                .map(
                  (field) => DropdownMenuItem(
                    value: field.id,
                    child: Text(
                      field.name,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                )
                .toList(),
            onChanged: (fieldId) {
              if (fieldId != null) {
                setState(() => _selectedSoilFieldId = fieldId);
              }
            },
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton.icon(
              onPressed: () => _pushScreen(
                SoilHealthCardUploadScreen(
                  fieldId: selectedField.id,
                  fieldName: selectedField.name,
                ),
              ),
              icon: const Icon(Icons.upload_file_rounded),
              label: const Text('Upload image or PDF'),
              style: ElevatedButton.styleFrom(
                backgroundColor: _brandBlue,
                foregroundColor: Colors.white,
              ),
            ),
          ),
          if (cards.isNotEmpty)
            Align(
              alignment: Alignment.centerRight,
              child: TextButton.icon(
                onPressed: () => _pushScreen(
                  SoilHealthCardScreen(
                    fieldId: selectedField.id,
                    fieldName: selectedField.name,
                  ),
                ),
                icon: const Icon(Icons.history_rounded, size: 17),
                label: Text(
                  '${cards.length} saved record${cards.length == 1 ? '' : 's'}',
                ),
              ),
            ),
        ],
      ),
    );
  }
}

enum _BookingPhaseState { completed, active, upcoming }

class _BookingPhaseInfo {
  final String title;
  final String subtitle;
  final IconData icon;
  final _BookingPhaseState state;

  const _BookingPhaseInfo({
    required this.title,
    required this.subtitle,
    required this.icon,
    required this.state,
  });
}

/// Home-screen tracker that shows every drone booking phase and an overall
/// determinate progress bar for the latest booking.
class _DroneBookingProgressCard extends StatelessWidget {
  final List<DroneScan> scans;

  const _DroneBookingProgressCard({required this.scans});

  static const _inkPrimary = Color(0xFF0B1F3A);
  static const _inkSecondary = Color(0xFF3A5374);
  static const _brandBlue = Color(0xFF0A66FF);

  @override
  Widget build(BuildContext context) {
    DroneScan? scan;
    for (final s in scans) {
      if (s.status != DroneScanStatus.cancelled) {
        scan = s;
        break;
      }
    }
    scan ??= scans.isNotEmpty ? scans.first : null;

    final status = scan?.status;
    final cancelled = status == DroneScanStatus.cancelled;
    const lateStatuses = {
      DroneScanStatus.inProgress,
      DroneScanStatus.processing,
      DroneScanStatus.aiAnalysis,
      DroneScanStatus.verification,
      DroneScanStatus.reportReady,
    };
    const analysisStatuses = {
      DroneScanStatus.processing,
      DroneScanStatus.aiAnalysis,
      DroneScanStatus.verification,
      DroneScanStatus.reportReady,
    };

    final requestDone = scan != null && !cancelled;
    final adminDone = requestDone && status != DroneScanStatus.requested;
    final pilotDone = requestDone && lateStatuses.contains(status);
    final pilotActive =
        !cancelled &&
        (status == DroneScanStatus.scheduled ||
            status == DroneScanStatus.droneAssigned);
    final arriveDone = requestDone && analysisStatuses.contains(status);
    final arriveActive = !cancelled && status == DroneScanStatus.inProgress;
    final reportDone = requestDone && status == DroneScanStatus.reportReady;
    final reportActive =
        !cancelled &&
        (status == DroneScanStatus.processing ||
            status == DroneScanStatus.aiAnalysis ||
            status == DroneScanStatus.verification);

    _BookingPhaseState stateOf({required bool done, required bool active}) {
      if (done) return _BookingPhaseState.completed;
      if (active) return _BookingPhaseState.active;
      return _BookingPhaseState.upcoming;
    }

    final double progress;
    switch (status) {
      case DroneScanStatus.requested:
        progress = 0.22;
        break;
      case DroneScanStatus.scheduled:
        progress = 0.44;
        break;
      case DroneScanStatus.droneAssigned:
        progress = 0.56;
        break;
      case DroneScanStatus.inProgress:
        progress = 0.72;
        break;
      case DroneScanStatus.processing:
      case DroneScanStatus.aiAnalysis:
      case DroneScanStatus.verification:
        progress = 0.90;
        break;
      case DroneScanStatus.reportReady:
        progress = 1.0;
        break;
      case DroneScanStatus.cancelled:
      case null:
        progress = 0.0;
        break;
    }

    final scheduledText = scan == null
        ? ''
        : [scan.date, scan.time]
              .where((s) => s.trim().isNotEmpty)
              .join(' at ');
    final bookedOnText = scan?.createdAt != null
        ? DateFormat('dd MMM yyyy, hh:mm a').format(scan!.createdAt!.toLocal())
        : null;

    final phases = <_BookingPhaseInfo>[
      _BookingPhaseInfo(
        title: 'Request Confirmed',
        subtitle: scan != null
            ? '${scan.scanType}${scheduledText.isNotEmpty ? ' • For $scheduledText' : ''}'
            : 'Waiting for a drone booking',
        icon: Icons.check_circle_rounded,
        state: stateOf(done: requestDone, active: false),
      ),
      _BookingPhaseInfo(
        title: adminDone ? 'Admin Approved' : 'Admin Approval',
        subtitle: adminDone
            ? 'Approved by hub centre â€¢ Pilot ${scan.operatorName}'
            : (stateOf(done: adminDone, active: requestDone) ==
                      _BookingPhaseState.active
                  ? 'Queued for admin approval and drone allocation'
                  : 'Pending request confirmation'),
        icon: adminDone
            ? Icons.check_circle_rounded
            : Icons.hourglass_top_rounded,
        state: stateOf(done: adminDone, active: requestDone),
      ),
      _BookingPhaseInfo(
        title: 'Pilot Dispatched',
        subtitle: pilotDone
            ? 'Pilot reached the farm location'
            : (pilotActive
                  ? 'Pilot ${scan?.operatorName ?? '-'} assigned â€¢ ETA 45 mins'
                  : 'Pending admin approval'),
        icon: pilotDone ? Icons.check_circle_rounded : Icons.flight_rounded,
        state: stateOf(done: pilotDone, active: pilotActive),
      ),
      _BookingPhaseInfo(
        title: 'Arrive & Calibration',
        subtitle: arriveDone
            ? 'Field boundaries mapped and sensors calibrated'
            : (arriveActive
                  ? 'Drone calibration and boundary alignment underway'
                  : 'Awaiting pilot arrival at farm'),
        icon: arriveDone
            ? Icons.check_circle_rounded
            : Icons.location_on_outlined,
        state: stateOf(done: arriveDone, active: arriveActive),
      ),
      _BookingPhaseInfo(
        title: reportDone ? 'Report Ready' : 'Flight & AI Report',
        subtitle: reportDone
            ? 'Full aerial scan completed and AI report verified'
            : (reportActive
                  ? 'AI is processing imagery and calculating crop indices'
                  : 'Autonomous multi-spectral crop scan flight'),
        icon: reportDone ? Icons.verified_rounded : Icons.radar_outlined,
        state: stateOf(done: reportDone, active: reportActive),
      ),
    ];

    final percent = (progress * 100).round();
    final accent = cancelled ? const Color(0xFFDC2626) : _brandBlue;

    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.96),
        borderRadius: BorderRadius.circular(22),
        border: Border.all(color: _brandBlue.withValues(alpha: 0.18)),
        boxShadow: [
          BoxShadow(
            color: _brandBlue.withValues(alpha: 0.08),
            blurRadius: 20,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: const Color(0xFFEAF2FF),
                  borderRadius: BorderRadius.circular(13),
                ),
                child: Icon(
                  cancelled
                      ? Icons.cancel_outlined
                      : Icons.flight_takeoff_rounded,
                  color: accent,
                  size: 22,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Drone booking progress',
                      style: TextStyle(
                        fontSize: 16.5,
                        fontWeight: FontWeight.w800,
                        color: _inkPrimary,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      cancelled
                          ? 'Latest booking was cancelled'
                          : (scan != null
                                ? (scan.fieldName ?? 'Field')
                                : 'Book a drone service to start tracking'),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        fontSize: 12,
                        color: _inkSecondary,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    if (!cancelled && scan != null) ...[
                      if (bookedOnText != null)
                        Text(
                          'Booked on: $bookedOnText',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 11.5,
                            color: _inkSecondary,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      if (scheduledText.isNotEmpty)
                        Text(
                          'For: $scheduledText',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 11.5,
                            color: _brandBlue,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                    ],
                  ],
                ),
              ),
              const SizedBox(width: 10),
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 6,
                ),
                decoration: BoxDecoration(
                  color: accent.withValues(alpha: 0.10),
                  borderRadius: BorderRadius.circular(999),
                ),
                child: Text(
                  cancelled ? 'CANCELLED' : '$percent%',
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w800,
                    color: accent,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          ClipRRect(
            borderRadius: BorderRadius.circular(999),
            child: TweenAnimationBuilder<double>(
              tween: Tween<double>(begin: 0, end: progress),
              duration: const Duration(milliseconds: 650),
              curve: Curves.easeOutCubic,
              builder: (context, value, _) {
                return LinearProgressIndicator(
                  value: value,
                  minHeight: 10,
                  backgroundColor: const Color(0xFFE6EFFF),
                  valueColor: AlwaysStoppedAnimation<Color>(accent),
                );
              },
            ),
          ),
          const SizedBox(height: 18),
          for (int i = 0; i < phases.length; i++)
            _buildPhaseRow(phases[i], isLast: i == phases.length - 1),
        ],
      ),
    );
  }

  Widget _buildPhaseRow(_BookingPhaseInfo phase, {required bool isLast}) {
    final bool done = phase.state == _BookingPhaseState.completed;
    final bool active = phase.state == _BookingPhaseState.active;
    final Color color = done
        ? _brandBlue
        : (active ? const Color(0xFF1D4ED8) : const Color(0xFF94A3B8));
    final Color bg = done
        ? const Color(0xFFEAF2FF)
        : (active ? const Color(0xFFDBEAFE) : const Color(0xFFF1F5F9));
    final String label = done ? 'DONE' : (active ? 'IN PROGRESS' : 'UPCOMING');

    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SizedBox(
            width: 34,
            child: Column(
              children: [
                Container(
                  width: 28,
                  height: 28,
                  decoration: BoxDecoration(color: bg, shape: BoxShape.circle),
                  child: Icon(phase.icon, size: 16, color: color),
                ),
                if (!isLast)
                  Expanded(
                    child: Container(
                      width: 2,
                      margin: const EdgeInsets.symmetric(vertical: 3),
                      color: done
                          ? _brandBlue.withValues(alpha: 0.35)
                          : const Color(0xFFE2E8F0),
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Padding(
              padding: EdgeInsets.only(bottom: isLast ? 0 : 14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          phase.title,
                          style: TextStyle(
                            fontSize: 13.5,
                            fontWeight: FontWeight.w800,
                            color: active
                                ? const Color(0xFF1D4ED8)
                                : (done ? _inkPrimary : _inkSecondary),
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Text(
                        label,
                        style: TextStyle(
                          fontSize: 9.5,
                          fontWeight: FontWeight.w800,
                          letterSpacing: 0.4,
                          color: color,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text(
                    phase.subtitle,
                    style: const TextStyle(
                      fontSize: 11.5,
                      height: 1.3,
                      color: _inkSecondary,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _PrimaryGlassCta extends StatefulWidget {
  final String label;
  final VoidCallback onTap;

  const _PrimaryGlassCta({required this.label, required this.onTap});

  @override
  State<_PrimaryGlassCta> createState() => _PrimaryGlassCtaState();
}

class _PrimaryGlassCtaState extends State<_PrimaryGlassCta> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTapDown: (_) => setState(() => _pressed = true),
      onTapUp: (_) {
        setState(() => _pressed = false);
        widget.onTap();
      },
      onTapCancel: () => setState(() => _pressed = false),
      child: AnimatedScale(
        scale: _pressed ? 0.975 : 1.0,
        duration: const Duration(milliseconds: 140),
        curve: Curves.easeOutCubic,
        child: Container(
          width: double.infinity,
          padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 24),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(999),
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFF0A66FF), Color(0xFF0044BD)],
            ),
            border: Border.all(
              color: Colors.white.withValues(alpha: 0.35),
              width: 1.1,
            ),
            boxShadow: [
              BoxShadow(
                color: const Color(0xFF0057E7).withValues(alpha: 0.34),
                blurRadius: 18,
                offset: const Offset(0, 7),
              ),
            ],
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text(
                widget.label,
                style: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  letterSpacing: -0.2,
                  color: Colors.white,
                ),
              ),
              const SizedBox(width: 8),
              const Icon(
                Icons.arrow_forward_rounded,
                size: 20,
                color: Colors.white,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _CircleGlassIconButton extends StatelessWidget {
  final IconData icon;
  final Color iconColor;
  final bool hasBadge;
  final VoidCallback onTap;

  const _CircleGlassIconButton({
    required this.icon,
    required this.iconColor,
    required this.onTap,
    this.hasBadge = false,
  });

  @override
  Widget build(BuildContext context) {
    return ClipOval(
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            onTap: onTap,
            customBorder: const CircleBorder(),
            child: Container(
              width: 42,
              height: 42,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [
                    Colors.white.withValues(alpha: 0.72),
                    Colors.white.withValues(alpha: 0.38),
                  ],
                ),
                border: Border.all(
                  color: Colors.white.withValues(alpha: 0.85),
                  width: 1.2,
                ),
              ),
              child: Stack(
                alignment: Alignment.center,
                children: [
                  Icon(icon, size: 21, color: iconColor),
                  if (hasBadge)
                    Positioned(
                      top: 10,
                      right: 11,
                      child: Container(
                        width: 7,
                        height: 7,
                        decoration: const BoxDecoration(
                          color: Color(0xFF0A66FF),
                          shape: BoxShape.circle,
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
