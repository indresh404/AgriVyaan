import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';

import '../models/field_explorer_models.dart';
import '../services/explorer_storage_service.dart';
import '../services/explorer_tile_server.dart';

/// Live satellite map shown directly inside the Crop tab.
///
/// It reuses the offline MapLibre page and tile server from the field explorer,
/// but renders only the selected field boundary with locked bounds and a strong
/// highlight. No navigation to a separate map screen is needed.
class CropFieldMap extends StatefulWidget {
  const CropFieldMap({
    super.key,
    required this.fieldName,
    required this.healthScore,
  });

  final String fieldName;
  final int healthScore;

  @override
  State<CropFieldMap> createState() => _CropFieldMapState();
}

class _CropFieldMapState extends State<CropFieldMap> {
  final ExplorerStorageService _storage = ExplorerStorageService();
  final ExplorerTileServer _tileServer = ExplorerTileServer();

  WebViewController? _controller;
  List<ExplorerField> _storedFields = [];
  ExplorerField? _selected;
  List<ExplorerNode> _nodes = [];
  bool _mapReady = false;
  bool _booting = true;
  String? _webError;
  String? _lastPushedName;

  @override
  void initState() {
    super.initState();
    _boot();
  }

  @override
  void didUpdateWidget(covariant CropFieldMap oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.fieldName != widget.fieldName ||
        oldWidget.healthScore != widget.healthScore) {
      _pushData(forceFit: oldWidget.fieldName != widget.fieldName);
    }
  }

  @override
  void dispose() {
    _tileServer.stop();
    super.dispose();
  }

  Future<void> _boot() async {
    if (mounted) {
      setState(() {
        _booting = true;
        _webError = null;
        _mapReady = false;
      });
    }
    try {
      await _storage.initialise();
      if (!_tileServer.isRunning) {
        await _tileServer.start();
      }
      final fields = await _storage.getFields();
      ExplorerField? selected;
      if (fields.isNotEmpty) selected = fields.first;
      final nodes = selected == null
          ? <ExplorerNode>[]
          : await _storage.getNodes(selected.id);
      if (!mounted) return;
      setState(() {
        _storedFields = fields;
        _selected = selected;
        _nodes = nodes;
      });
      _createController();
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _booting = false;
        _webError = 'Could not load the crop map.';
      });
    }
  }

  void _createController() {
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0xFF071726))
      ..addJavaScriptChannel(
        'ExplorerBridge',
        onMessageReceived: (message) => _onBridgeMessage(message.message),
      )
      ..setNavigationDelegate(
        NavigationDelegate(
          onWebResourceError: (error) {
            if (error.isForMainFrame == true && mounted) {
              setState(() {
                _booting = false;
                _webError = 'Map could not open. Tap retry.';
              });
            }
          },
        ),
      )
      ..loadRequest(Uri.parse('${_tileServer.baseUrl}/map'));
    if (mounted) setState(() {});
  }

  void _onBridgeMessage(String raw) {
    Map<String, dynamic> data;
    try {
      data = Map<String, dynamic>.from(jsonDecode(raw) as Map);
    } catch (_) {
      return;
    }
    if (data['type'] == 'ready') {
      if (!mounted) return;
      setState(() {
        _mapReady = true;
        _booting = false;
        _webError = null;
      });
      _pushLayers();
      _runJs('explorerApi.setBase("satellite");');
      _pushData(forceFit: true);
    } else if (data['type'] == 'mapError') {
      // Tile failures are non-fatal: the highlighted boundary still renders
      // on the dark MapLibre background.
      if (mounted) {
        setState(() => _booting = false);
      }
    }
  }

  void _runJs(String script) {
    final controller = _controller;
    if (!_mapReady || controller == null) return;
    controller.runJavaScript(script).catchError((_) {});
  }

  void _pushLayers() {
    for (final entry in const {
      'boundary': true,
      'corners': true,
      'nodes': true,
      'suspicious': true,
      'water': true,
      'healthy': true,
      'custom': true,
      'labels': true,
    }.entries) {
      _runJs('explorerApi.setLayer(${jsonEncode(entry.key)}, ${entry.value});');
    }
  }

  void _pushData({bool forceFit = false}) {
    if (!_mapReady) return;
    final source =
        _selected ?? (_storedFields.isNotEmpty ? _storedFields.first : null);
    if (source == null) return;
    final displayName = widget.fieldName.trim().isEmpty
        ? source.name
        : widget.fieldName.trim();
    final fieldsJson = [
      {
        'id': source.id,
        'name': displayName,
        'acres': source.acres,
        'centroid': source.centroid.toJson(),
        'boundary': source.boundary.map((p) => p.toJson()).toList(),
        'corners': source.corners
            .map((c) => {'name': c.name, 'position': c.position.toJson()})
            .toList(),
      },
    ];
    final nodesJson = _nodes
        .map(
          (n) => {
            'id': n.id,
            'name': n.name,
            'category': n.category.name,
            'group': n.category.group,
            'color': _hex(n.category.color),
            'isArea': n.category.isArea,
            'lng': n.position.lng,
            'lat': n.position.lat,
            'radius': n.radiusM,
          },
        )
        .toList();
    _runJs('explorerApi.setFields(${jsonEncode(fieldsJson)});');
    _runJs('explorerApi.setNodes(${jsonEncode(nodesJson)});');
    if (forceFit || _lastPushedName != displayName) {
      _lastPushedName = displayName;
      _runJs('explorerApi.fitField(${jsonEncode(source.id)});');
    }
  }

  String _hex(Color color) {
    final value = color.toARGB32();
    return '#${(value & 0xFFFFFF).toRadixString(16).padLeft(6, '0')}';
  }

  @override
  Widget build(BuildContext context) {
    final hasField = _selected != null;
    return AspectRatio(
      aspectRatio: 1.28,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(16),
        child: Stack(
          fit: StackFit.expand,
          children: [
            const ColoredBox(color: Color(0xFF071726)),
            if (_controller != null) WebViewWidget(controller: _controller!),
            if (_booting && _webError == null)
              const ColoredBox(
                color: Color(0xFF071726),
                child: Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      CircularProgressIndicator(color: Color(0xFF60A5FA)),
                      SizedBox(height: 10),
                      Text(
                        'Loading crop map...',
                        style: TextStyle(color: Colors.white70, fontSize: 12),
                      ),
                    ],
                  ),
                ),
              ),
            if (!_booting && !hasField && _webError == null)
              const ColoredBox(
                color: Color(0xFF071726),
                child: Center(
                  child: Padding(
                    padding: EdgeInsets.all(20),
                    child: Text(
                      'No field boundary found yet.\nAdd a crop to see its map.',
                      textAlign: TextAlign.center,
                      style: TextStyle(color: Colors.white70, height: 1.4),
                    ),
                  ),
                ),
              ),
            if (_webError != null)
              ColoredBox(
                color: const Color(0xE6071726),
                child: Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(
                        Icons.map_outlined,
                        color: Color(0xFF93C5FD),
                        size: 34,
                      ),
                      const SizedBox(height: 8),
                      Text(
                        _webError!,
                        style: const TextStyle(
                          color: Colors.white,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      const SizedBox(height: 10),
                      FilledButton.tonalIcon(
                        onPressed: _boot,
                        icon: const Icon(Icons.refresh_rounded, size: 18),
                        label: const Text('Retry map'),
                      ),
                    ],
                  ),
                ),
              ),
            if (_mapReady && hasField && _webError == null)
              Positioned(
                top: 10,
                left: 10,
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 6,
                  ),
                  decoration: BoxDecoration(
                    color: const Color(0xD9071726),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(
                      color: Colors.white.withValues(alpha: 0.28),
                    ),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(
                        Icons.crop_free_rounded,
                        color: Color(0xFF60A5FA),
                        size: 15,
                      ),
                      const SizedBox(width: 6),
                      ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 190),
                        child: Text(
                          'Selected crop · ${widget.fieldName}',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 11.5,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            if (_mapReady && hasField && _webError == null)
              Positioned(
                right: 10,
                bottom: 10,
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 9,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color: const Color(0xD9071726),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(
                      color: const Color(0xFF60A5FA).withValues(alpha: 0.55),
                    ),
                  ),
                  child: Text(
                    'Health ${widget.healthScore}/100',
                    style: const TextStyle(
                      color: Color(0xFFBFDBFE),
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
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
