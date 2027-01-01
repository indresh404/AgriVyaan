import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:geolocator/geolocator.dart';

import '../models/field_explorer_models.dart';

/// Straight-line, offline GPS guidance to a field corner or observation.
///
/// This is deliberately not road routing: it shows the direction and distance
/// to the point, with GPS accuracy, and warns about obstacles.
class FieldNavigationScreen extends StatefulWidget {
  final String targetName;
  final ExplorerLatLng target;
  final ExplorerField? field;
  final bool isArea;
  final String? arrivalAction;
  final String? actionCategory;

  const FieldNavigationScreen({
    super.key,
    required this.targetName,
    required this.target,
    this.field,
    this.isArea = false,
    this.arrivalAction,
    this.actionCategory,
  });

  @override
  State<FieldNavigationScreen> createState() => _FieldNavigationScreenState();
}

class _FieldNavigationScreenState extends State<FieldNavigationScreen> {
  StreamSubscription<Position>? _subscription;
  Position? _position;
  bool _starting = true;
  String? _error;
  bool _arrived = false;
  bool _paused = false;
  String _permissionState = '';

  @override
  void initState() {
    super.initState();
    _start();
  }

  @override
  void dispose() {
    _subscription?.cancel();
    super.dispose();
  }

  Future<void> _start() async {
    setState(() {
      _starting = true;
      _error = null;
    });
    try {
      final serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) {
        setState(() {
          _starting = false;
          _permissionState = 'Location service is off';
          _error =
              'Turn on phone location (GPS). Straight-line guidance still works without internet after that.';
        });
        return;
      }
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }
      if (permission == LocationPermission.denied ||
          permission == LocationPermission.deniedForever) {
        setState(() {
          _starting = false;
          _permissionState = 'Permission off';
          _error = permission == LocationPermission.deniedForever
              ? 'Location permission is blocked. Open phone settings to allow it.'
              : 'Location permission is needed to guide you to this point.';
        });
        return;
      }
      final settings = AndroidSettings(
        accuracy: LocationAccuracy.bestForNavigation,
        distanceFilter: 1,
        intervalDuration: const Duration(seconds: 1),
      );
      _subscription =
          Geolocator.getPositionStream(locationSettings: settings).listen(
        (position) {
          if (!mounted) return;
          setState(() {
            _position = position;
            _starting = false;
            final distance = GeoMath.distanceMeters(
              ExplorerLatLng(position.latitude, position.longitude),
              widget.target,
            );
            if (!_arrived && distance <= 10) {
              _arrived = true;
              HapticFeedback.heavyImpact();
              SystemSound.play(SystemSoundType.alert);
            } else if (distance > 20) {
              _arrived = false;
            }
          });
        },
        onError: (Object error) {
          if (mounted) {
            setState(() {
              _starting = false;
              _error = 'GPS signal was lost. Move to open sky.';
            });
          }
        },
      );
      final position = await Geolocator.getCurrentPosition(
        desiredAccuracy: LocationAccuracy.bestForNavigation,
        timeLimit: const Duration(seconds: 25),
      );
      if (mounted) {
        setState(() {
          _position = position;
          _starting = false;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _starting = false;
          _error = 'Could not start GPS. Move to open sky and retry.';
        });
      }
    }
  }

  double? get _distance => _position == null
      ? null
      : GeoMath.distanceMeters(
          ExplorerLatLng(_position!.latitude, _position!.longitude),
          widget.target,
        );

  double? get _bearing => _position == null
      ? null
      : GeoMath.bearingDegrees(
          ExplorerLatLng(_position!.latitude, _position!.longitude),
          widget.target,
        );

  String _distanceText(double meters) {
    if (meters < 1000) return '${meters.toStringAsFixed(0)} m';
    return '${(meters / 1000).toStringAsFixed(2)} km';
  }

  String _directionText(double bearing) {
    const names = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
    final index = ((bearing + 22.5) ~/ 45) % 8;
    return names[index];
  }

  @override
  Widget build(BuildContext context) {
    final distance = _distance;
    final bearing = _bearing;
    final heading = _position?.heading;
    final hasHeading = heading != null && heading >= 0;
    final arrowRotation = bearing == null
        ? 0.0
        : ((bearing - (hasHeading ? heading : 0)) * math.pi / 180);
    final accuracy = _position?.accuracy;

    return Scaffold(
      backgroundColor: const Color(0xFF071726),
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        foregroundColor: Colors.white,
        elevation: 0,
        title: const Text(
          'Walk to point',
          style: TextStyle(fontWeight: FontWeight.w800, fontSize: 17),
        ),
        actions: [
          IconButton(
            tooltip: _paused ? 'Resume' : 'Pause',
            onPressed: () => setState(() => _paused = !_paused),
            icon: Icon(_paused
                ? Icons.play_arrow_rounded
                : Icons.pause_rounded),
          ),
          IconButton(
            tooltip: 'Recentre',
            onPressed: _start,
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
                child: Column(
                  children: [
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(18),
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(22),
                        gradient: const LinearGradient(
                          colors: [Color(0xFF0B2C46), Color(0xFF0B3F5A)],
                        ),
                        border: Border.all(color: const Color(0xFF1D6A86)),
                      ),
                      child: Column(
                        children: [
                          Icon(
                            widget.isArea
                                ? Icons.my_location_rounded
                                : Icons.place_rounded,
                            color: const Color(0xFF4DD0E1),
                            size: 26,
                          ),
                          const SizedBox(height: 6),
                          Text(
                            widget.targetName,
                            textAlign: TextAlign.center,
                            style: const TextStyle(
                              color: Colors.white,
                              fontWeight: FontWeight.w800,
                              fontSize: 18,
                            ),
                          ),
                          if (widget.field != null)
                            Text(
                              widget.field!.name,
                              style: const TextStyle(
                                color: Color(0xFF8FC8DB),
                                fontSize: 12,
                              ),
                            ),
                          const SizedBox(height: 18),
                          if (_starting)
                            const Padding(
                              padding: EdgeInsets.all(18),
                              child: CircularProgressIndicator(
                                color: Color(0xFF4DD0E1),
                              ),
                            )
                          else if (distance != null)
                            Column(
                              children: [
                                Transform.rotate(
                                  angle: arrowRotation,
                                  child: Icon(
                                    Icons.navigation_rounded,
                                    size: 92,
                                    color: _arrived
                                        ? const Color(0xFF66BB6A)
                                        : const Color(0xFF4DD0E1),
                                  ),
                                ),
                                const SizedBox(height: 8),
                                Text(
                                  _arrived
                                      ? 'You have arrived'
                                      : _distanceText(distance),
                                  style: TextStyle(
                                    color: _arrived
                                        ? const Color(0xFF81C784)
                                        : Colors.white,
                                    fontSize: 34,
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  _arrived
                                      ? 'This point is within 10 m of you.'
                                      : bearing == null
                                          ? ''
                                          : 'Walk ${_directionText(bearing)} · bearing ${bearing.toStringAsFixed(0)}°',
                                  style: const TextStyle(
                                    color: Color(0xFF9FD3E4),
                                    fontSize: 13,
                                  ),
                                ),
                              ],
                            ),
                          const SizedBox(height: 14),
                          Wrap(
                            alignment: WrapAlignment.center,
                            spacing: 8,
                            runSpacing: 8,
                            children: [
                              _chip(
                                Icons.gps_fixed_rounded,
                                accuracy == null
                                    ? 'GPS accuracy unknown'
                                    : 'GPS ±${accuracy.toStringAsFixed(0)} m',
                                accuracy != null && accuracy > 20
                                    ? const Color(0xFFFFB74D)
                                    : const Color(0xFF80CBC4),
                              ),
                              _chip(
                                Icons.straighten_rounded,
                                _position == null
                                    ? 'Waiting for GPS'
                                    : 'Target ${widget.target.lat.toStringAsFixed(5)}, ${widget.target.lng.toStringAsFixed(5)}',
                                const Color(0xFF90CAF9),
                              ),
                              _chip(
                                Icons.explore_off_rounded,
                                'Works offline',
                                const Color(0xFFA5D6A7),
                              ),
                            ],
                          ),
                          if (_position != null && accuracy != null && accuracy > 20) ...[
                            const SizedBox(height: 10),
                            const Text(
                              'GPS accuracy is poor. Move away from trees or walls before trusting the arrow.',
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                color: Color(0xFFFFCC80),
                                fontSize: 11,
                              ),
                            ),
                          ],
                          if (_paused) ...[
                            const SizedBox(height: 10),
                            const Text(
                              'Paused. The arrow is not updating.',
                              style: TextStyle(
                                color: Color(0xFFFFCC80),
                                fontSize: 11,
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                    if (widget.arrivalAction != null && widget.arrivalAction!.isNotEmpty) ...[
                      const SizedBox(height: 14),
                      _ArrivalActionCard(
                        arrived: _arrived,
                        actionText: widget.arrivalAction!,
                        category: widget.actionCategory,
                      ),
                    ],
                    if (_error != null) ...[
                      const SizedBox(height: 16),
                      _InfoCard(
                        icon: Icons.warning_amber_rounded,
                        title: _permissionState.isEmpty
                            ? 'GPS problem'
                            : _permissionState,
                        body: _error!,
                        action: TextButton(
                          onPressed: _start,
                          child: const Text('Try again'),
                        ),
                      ),
                    ],
                    const SizedBox(height: 16),
                    const _InfoCard(
                      icon: Icons.info_outline_rounded,
                      title: 'How this works',
                      body:
                          'This is straight-line guidance using your phone GPS. '
                          'It is not road or path routing. Watch for roads, fences, '
                          'water channels and crops while walking. It works without '
                          'mobile internet, but the first GPS fix can take up to a minute.',
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton.icon(
                            onPressed: () {
                              Clipboard.setData(ClipboardData(
                                text:
                                    '${widget.target.lat}, ${widget.target.lng}',
                              ));
                              ScaffoldMessenger.of(context).showSnackBar(
                                const SnackBar(
                                  content: Text('Coordinates copied'),
                                ),
                              );
                            },
                            icon: const Icon(Icons.copy_rounded, size: 18),
                            label: const Text('Copy point'),
                            style: OutlinedButton.styleFrom(
                              foregroundColor: const Color(0xFF4DD0E1),
                              side: const BorderSide(color: Color(0xFF1D6A86)),
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: FilledButton.icon(
                            onPressed: _start,
                            icon: const Icon(Icons.my_location_rounded, size: 18),
                            label: const Text('Recentre'),
                            style: FilledButton.styleFrom(
                              backgroundColor: const Color(0xFF00838F),
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      'Position is approximate. The target marker is where you '
                      'dropped the note, not a surveyed point.',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: 10,
                        color: Colors.white.withValues(alpha: 0.55),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _chip(IconData icon, String label, Color color) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: color.withValues(alpha: 0.35)),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 14, color: color),
            const SizedBox(width: 5),
            Text(
              label,
              style: TextStyle(color: color, fontSize: 10, fontWeight: FontWeight.w700),
            ),
          ],
        ),
      );
}

class _ArrivalActionCard extends StatelessWidget {
  final bool arrived;
  final String actionText;
  final String? category;

  const _ArrivalActionCard({
    required this.arrived,
    required this.actionText,
    this.category,
  });

  @override
  Widget build(BuildContext context) {
    final cat = (category ?? '').toLowerCase();
    final icon = cat.contains('water')
        ? Icons.water_drop_rounded
        : cat.contains('pest')
            ? Icons.bug_report_rounded
            : cat.contains('disease')
                ? Icons.eco_rounded
                : Icons.fact_check_rounded;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: arrived ? const Color(0xFF14532D) : const Color(0xFF0F2942),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(
          color: arrived ? const Color(0xFF4ADE80) : const Color(0xFF38BDF8),
          width: arrived ? 1.8 : 1.0,
        ),
      ),
      child: Row(
        children: [
          CircleAvatar(
            radius: 22,
            backgroundColor: arrived
                ? const Color(0xFF22C55E).withValues(alpha: 0.25)
                : const Color(0xFF38BDF8).withValues(alpha: 0.18),
            child: Icon(
              icon,
              color: arrived ? const Color(0xFF86EFAC) : const Color(0xFF7DD3FC),
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  arrived ? 'Arrived — Action Required' : 'Action on Arrival',
                  style: TextStyle(
                    color: arrived ? const Color(0xFF86EFAC) : const Color(0xFF7DD3FC),
                    fontSize: 11.5,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  actionText,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 14.5,
                    fontWeight: FontWeight.w700,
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

class _InfoCard extends StatelessWidget {
  final IconData icon;
  final String title;
  final String body;
  final Widget? action;

  const _InfoCard({
    required this.icon,
    required this.title,
    required this.body,
    this.action,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.06),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.white.withValues(alpha: 0.10)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, size: 18, color: const Color(0xFF4DD0E1)),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  title,
                  style: const TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.w700,
                    fontSize: 13,
                  ),
                ),
              ),
              if (action != null) action!,
            ],
          ),
          const SizedBox(height: 6),
          Text(
            body,
            style: const TextStyle(
              color: Color(0xFFB8D8E4),
              fontSize: 12,
              height: 1.45,
            ),
          ),
        ],
      ),
    );
  }
}
