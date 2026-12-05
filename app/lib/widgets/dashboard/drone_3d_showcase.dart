import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:webview_flutter/webview_flutter.dart';
import '../../models/drone_type.dart';
import 'glass_container.dart';

class Drone3DShowcase extends StatefulWidget {
  final DroneCategory selectedCategory;
  final bool scanEnabled;
  final bool sprayEnabled;
  final VoidCallback onToggleEffect;

  const Drone3DShowcase({
    super.key,
    required this.selectedCategory,
    required this.scanEnabled,
    required this.sprayEnabled,
    required this.onToggleEffect,
  });

  @override
  State<Drone3DShowcase> createState() => _Drone3DShowcaseState();
}

class _Drone3DShowcaseState extends State<Drone3DShowcase> {
  late final WebViewController _controller;
  HttpServer? _server;
  bool _isReady = false;

  @override
  void initState() {
    super.initState();
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(Colors.transparent)
      ..setNavigationDelegate(
        NavigationDelegate(
          onPageFinished: (_) {
            if (!mounted) return;
            setState(() => _isReady = true);
            _syncAll();
          },
        ),
      );
    _startLocalServerAndLoad();
  }

  Future<void> _startLocalServerAndLoad() async {
    try {
      final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      _server = server;
      server.listen((HttpRequest request) async {
        final path = request.uri.path;
        String? assetPath;
        ContentType contentType = ContentType.binary;

        if (path == '/' || path == '/drone_viewer.html') {
          assetPath = 'assets/drone_viewer.html';
          contentType = ContentType.html;
        } else if (path == '/f450_drone.glb') {
          assetPath = 'assets/f450_drone.glb';
        } else if (path == '/spraying_drone.glb') {
          assetPath = 'assets/spraying_drone.glb';
        }

        if (assetPath != null) {
          try {
            final data = await rootBundle.load(assetPath);
            request.response.headers.contentType = contentType;
            request.response.headers.add('Access-Control-Allow-Origin', '*');
            request.response.add(data.buffer.asUint8List());
          } catch (_) {
            request.response.statusCode = HttpStatus.notFound;
          }
        } else {
          request.response.statusCode = HttpStatus.notFound;
        }
        await request.response.close();
      });

      if (mounted) {
        await _controller.loadRequest(
          Uri.parse('http://127.0.0.1:${server.port}/drone_viewer.html'),
        );
      }
    } catch (e) {
      debugPrint('Failed to start 3D asset server: $e');
    }
  }

  @override
  void dispose() {
    _server?.close(force: true);
    super.dispose();
  }

  @override
  void didUpdateWidget(covariant Drone3DShowcase oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!_isReady) return;
    if (oldWidget.selectedCategory != widget.selectedCategory) {
      _selectDrone(widget.selectedCategory);
    }
    if (oldWidget.scanEnabled != widget.scanEnabled) {
      _controller.runJavaScript(
        'window.AgriVyaan3D?.setScanEnabled(${widget.scanEnabled});',
      );
    }
    if (oldWidget.sprayEnabled != widget.sprayEnabled) {
      _controller.runJavaScript(
        'window.AgriVyaan3D?.setSprayEnabled(${widget.sprayEnabled});',
      );
    }
  }

  void _syncAll() {
    _selectDrone(widget.selectedCategory);
    _controller.runJavaScript(
      'window.AgriVyaan3D?.setScanEnabled(${widget.scanEnabled});'
      'window.AgriVyaan3D?.setSprayEnabled(${widget.sprayEnabled});',
    );
  }

  void _selectDrone(DroneCategory category) {
    final typeStr = category == DroneCategory.survey ? 'survey' : 'spraying';
    _controller.runJavaScript(
      'window.AgriVyaan3D?.selectDrone("$typeStr");',
    );
  }

  void _replayAnimation() {
    if (!_isReady) return;
    _controller.runJavaScript('window.AgriVyaan3D?.replayAnimation();');
  }

  @override
  Widget build(BuildContext context) {
    final isSurvey = widget.selectedCategory == DroneCategory.survey;
    final effectActive = isSurvey ? widget.scanEnabled : widget.sprayEnabled;

    return AspectRatio(
      aspectRatio: 1.05,
      child: GlassContainer(
        borderRadius: 24,
        backgroundColor: Colors.white.withValues(alpha: 0.22),
        child: Stack(
          fit: StackFit.expand,
          children: [
            RepaintBoundary(
              child: WebViewWidget(controller: _controller),
            ),
            if (!_isReady)
              const Center(
                child: CircularProgressIndicator(
                  color: Color(0xFF0057E7),
                  strokeWidth: 2.5,
                ),
              ),
            // Top-left effect & replay controls
            Positioned(
              top: 12,
              left: 12,
              child: Row(
                children: [
                  _MiniGlassButton(
                    icon: Icons.replay_rounded,
                    label: 'Replay',
                    onTap: _replayAnimation,
                  ),
                  const SizedBox(width: 8),
                  _MiniGlassButton(
                    icon: isSurvey
                        ? Icons.radar_rounded
                        : Icons.water_drop_rounded,
                    label: isSurvey
                        ? (effectActive ? 'Scan ON' : 'Scan OFF')
                        : (effectActive ? 'Spray ON' : 'Spray OFF'),
                    isActive: effectActive,
                    onTap: widget.onToggleEffect,
                  ),
                ],
              ),
            ),
            // Bottom-right circular 3D indicator
            Positioned(
              bottom: 12,
              right: 12,
              child: GestureDetector(
                onTap: _replayAnimation,
                child: GlassContainer(
                  borderRadius: 16,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 8,
                  ),
                  backgroundColor: Colors.white.withValues(alpha: 0.78),
                  child: const Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        Icons.view_in_ar_rounded,
                        size: 20,
                        color: Color(0xFF191B24),
                      ),
                      SizedBox(height: 2),
                      Text(
                        '3D',
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                          color: Color(0xFF191B24),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MiniGlassButton extends StatelessWidget {
  final IconData icon;
  final String label;
  final bool isActive;
  final VoidCallback onTap;

  const _MiniGlassButton({
    required this.icon,
    required this.label,
    this.isActive = false,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: GlassContainer(
        borderRadius: 999,
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        backgroundColor: isActive
            ? const Color(0xFF0057E7).withValues(alpha: 0.85)
            : Colors.white.withValues(alpha: 0.75),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              icon,
              size: 14,
              color: isActive ? Colors.white : const Color(0xFF191B24),
            ),
            const SizedBox(width: 5),
            Text(
              label,
              style: TextStyle(
                fontSize: 11.5,
                fontWeight: FontWeight.w600,
                color: isActive ? Colors.white : const Color(0xFF191B24),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
