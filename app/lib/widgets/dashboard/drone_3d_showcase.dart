import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:webview_flutter/webview_flutter.dart';
import '../../models/drone_type.dart';
import 'glass_container.dart';

class Drone3DShowcase extends StatefulWidget {
  final DroneCategory selectedCategory;
  final int slideDirection;

  const Drone3DShowcase({
    super.key,
    required this.selectedCategory,
    required this.slideDirection,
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
      _selectDrone(widget.selectedCategory, widget.slideDirection);
    }
  }

  void _syncAll() {
    _selectDrone(widget.selectedCategory, widget.slideDirection);
  }

  void _selectDrone(DroneCategory category, int direction) {
    final typeStr = switch (category) {
      DroneCategory.survey => 'survey',
      DroneCategory.spraying => 'spraying',
      DroneCategory.both => 'both',
    };
    _controller.runJavaScript(
      'window.AgriVyaan3D?.selectDrone("$typeStr", $direction);',
    );
  }

  @override
  Widget build(BuildContext context) {
    return AspectRatio(
      aspectRatio: 1.05,
      child: GlassContainer(
        borderRadius: 20,
        padding: const EdgeInsets.all(2),
        backgroundColor: Colors.white.withValues(alpha: 0.04),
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
          ],
        ),
      ),
    );
  }
}
