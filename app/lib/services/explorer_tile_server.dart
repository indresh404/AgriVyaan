import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/services.dart';
import 'package:http/http.dart' as http;
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../models/field_explorer_models.dart';

/// A tiny loopback web server that feeds MapLibre GL JS, its bundled JS/CSS and
/// satellite tiles to the WebView.
///
/// Serving the page and the tiles from the same local origin makes the map work
/// with no internet at all: downloaded tiles are read from disk, and the HTML
/// plus MapLibre script are app assets. Only missing tiles touch the network.
class ExplorerTileServer {
  ExplorerTileServer();

  HttpServer? _server;
  Directory? _cacheDir;
  bool _allowNetwork = true;

  bool get isRunning => _server != null;
  int get port => _server?.port ?? 0;
  bool get allowNetwork => _allowNetwork;
  set allowNetwork(bool value) => _allowNetwork = value;

  String get baseUrl => 'http://127.0.0.1:$port';

  static const _sources = <String, _TileSource>{
    'sat': _TileSource(
      id: 'sat',
      urlTemplate:
          'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
      maxZoom: 18,
      fallbackUrlTemplates: [
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
      ],
    ),
    'labels': _TileSource(
      id: 'labels',
      urlTemplate:
          'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
      maxZoom: 17,
    ),
    'osm': _TileSource(
      id: 'osm',
      urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
      maxZoom: 18,
    ),
  };

  Future<void> start() async {
    if (_server != null) return;
    final support = await getApplicationSupportDirectory();
    _cacheDir = Directory(p.join(support.path, 'explorer_tiles'));
    await _cacheDir!.create(recursive: true);
    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    _server = server;
    server.listen(_handle, onError: (_) {});
  }

  Future<void> stop() async {
    await _server?.close(force: true);
    _server = null;
  }

  Directory? get cacheDirectory => _cacheDir;

  Future<void> _handle(HttpRequest request) async {
    try {
      _cors(request.response);
      final path = request.uri.path;
      if (path == '/' || path == '/map' || path == '/index.html') {
        final html = await rootBundle.loadString('assets/field_explorer.html');
        await _write(request.response, 'text/html; charset=utf-8',
            utf8.encode(html));
        return;
      }
      if (path == '/maplibre-gl.js') {
        final data = await rootBundle.load('assets/maplibre-gl.js');
        await _write(request.response, 'application/javascript',
            data.buffer.asUint8List());
        return;
      }
      if (path == '/maplibre-gl.css') {
        final data = await rootBundle.load('assets/maplibre-gl.css');
        await _write(request.response, 'text/css',
            data.buffer.asUint8List());
        return;
      }
      if (path == '/style.json') {
        final style = _styleJson();
        await _write(request.response, 'application/json; charset=utf-8',
            utf8.encode(style));
        return;
      }
      if (path.startsWith('/tiles/')) {
        await _serveTile(request, path);
        return;
      }
      if (path == '/health') {
        await _write(request.response, 'text/plain', 'ok'.codeUnits);
        return;
      }
      request.response.statusCode = HttpStatus.notFound;
      await request.response.close();
    } catch (_) {
      try {
        request.response.statusCode = HttpStatus.internalServerError;
        await request.response.close();
      } catch (_) {}
    }
  }

  Future<void> _serveTile(HttpRequest request, String path) async {
    final parts = path.split('/');
    // /tiles/<source>/<z>/<x>/<y>.png
    if (parts.length < 6) {
      request.response.statusCode = HttpStatus.badRequest;
      await request.response.close();
      return;
    }
    final sourceId = parts[2];
    final source = _sources[sourceId];
    final z = int.tryParse(parts[3]);
    final x = int.tryParse(parts[4]);
    final y = int.tryParse(parts[5].replaceAll('.png', ''));
    if (source == null || z == null || x == null || y == null) {
      request.response.statusCode = HttpStatus.badRequest;
      await request.response.close();
      return;
    }
    final file = _tileFile(sourceId, z, x, y);
    if (await file.exists() && await file.length() > 0) {
      request.response.headers.set('Cache-Control', 'public, max-age=31536000');
      await _write(request.response, 'image/png', await file.readAsBytes());
      return;
    }
    if (!_allowNetwork) {
      request.response.statusCode = HttpStatus.noContent;
      await request.response.close();
      return;
    }
    final bytes = await _downloadTile(source, z, x, y);
    if (bytes == null) {
      request.response.statusCode = HttpStatus.noContent;
      await request.response.close();
      return;
    }
    request.response.headers.set('Cache-Control', 'public, max-age=86400');
    await _write(request.response, 'image/png', bytes);
  }

  Future<List<int>?> _downloadTile(
      _TileSource source, int z, int x, int y) async {
    final templates = [source.urlTemplate, ...source.fallbackUrlTemplates];
    for (final template in templates) {
      try {
        final uri = Uri.parse(template
            .replaceAll('{z}', '$z')
            .replaceAll('{x}', '$x')
            .replaceAll('{y}', '$y'));
        final response = await http.get(
          uri,
          headers: const {
            'User-Agent': 'AgriVyaan/1.0 (offline field explorer)',
          },
        ).timeout(const Duration(seconds: 8));
        if (response.statusCode != 200 || response.bodyBytes.isEmpty) continue;
        if (!_isImage(response.bodyBytes)) continue;
        final file = _tileFile(source.id, z, x, y);
        await file.parent.create(recursive: true);
        await file.writeAsBytes(response.bodyBytes, flush: true);
        return response.bodyBytes;
      } catch (_) {
        // Try the next fallback source.
      }
    }
    return null;
  }

  /// Downloads satellite + label tiles covering [bounds] for offline use.
  ///
  /// Returns the number of new tiles written. [onProgress] receives
  /// `(done, total)`.
  Future<int> downloadArea(
    ExplorerBounds bounds, {
    int minZoom = 15,
    int maxZoom = 18,
    bool includeStreets = false,
    int maxTiles = 6000,
    void Function(int done, int total)? onProgress,
    bool Function()? isCancelled,
  }) async {
    await start();
    final padded = _expand(bounds, 0.08);
    final jobs = <Future<void> Function()>[];
    final sources = <String>['sat', 'labels', if (includeStreets) 'osm'];
    var total = 0;
    var capped = false;

    for (var z = minZoom; z <= maxZoom && !capped; z++) {
      final minX = _lonToTileX(padded.west, z);
      final maxX = _lonToTileX(padded.east, z);
      final minY = _latToTileY(padded.north, z);
      final maxY = _latToTileY(padded.south, z);
      for (var x = minX; x <= maxX && !capped; x++) {
        for (var y = minY; y <= maxY && !capped; y++) {
          for (final sourceId in sources) {
            total++;
            if (total >= maxTiles) {
              capped = true;
              break;
            }
            jobs.add(() async {
              final file = _tileFile(sourceId, z, x, y);
              if (await file.exists() && await file.length() > 0) return;
              await _downloadTile(_sources[sourceId]!, z, x, y);
            });
          }
        }
      }
    }

    var done = 0;
    var written = 0;
    const batchSize = 6;
    for (var i = 0; i < jobs.length; i += batchSize) {
      if (isCancelled?.call() == true) break;
      final batch = jobs.skip(i).take(batchSize).toList();
      await Future.wait(batch.map((job) => job()));
      done += batch.length;
      written += batch.length;
      onProgress?.call(done, jobs.length);
    }
    return written;
  }

  Future<Map<String, int>> cacheStats() async {
    final dir = _cacheDir;
    if (dir == null || !await dir.exists()) {
      return {'files': 0, 'bytes': 0};
    }
    var files = 0;
    var bytes = 0;
    await for (final entity in dir.list(recursive: true, followLinks: false)) {
      if (entity is File) {
        files++;
        bytes += await entity.length();
      }
    }
    return {'files': files, 'bytes': bytes};
  }

  Future<void> clearCache() async {
    final dir = _cacheDir;
    if (dir == null) return;
    if (await dir.exists()) await dir.delete(recursive: true);
    await dir.create(recursive: true);
  }

  Future<int> estimateTiles(
    ExplorerBounds bounds, {
    int minZoom = 15,
    int maxZoom = 18,
    bool includeStreets = false,
  }) async {
    final padded = _expand(bounds, 0.08);
    var total = 0;
    final sourceCount = includeStreets ? 3 : 2;
    for (var z = minZoom; z <= maxZoom; z++) {
      final width = _lonToTileX(padded.east, z) -
          _lonToTileX(padded.west, z) +
          1;
      final height = _latToTileY(padded.south, z) -
          _latToTileY(padded.north, z) +
          1;
      total += width * height * sourceCount;
    }
    return total;
  }

  File _tileFile(String source, int z, int x, int y) => File(
        p.join(_cacheDir!.path, source, '$z', '$x', '$y.png'),
      );

  Future<void> _write(
      HttpResponse response, String contentType, List<int> bytes) async {
    response.headers.contentType = ContentType.parse(contentType);
    response.headers.set('Access-Control-Allow-Origin', '*');
    response.contentLength = bytes.length;
    response.add(bytes);
    await response.close();
  }

  void _cors(HttpResponse response) {
    response.headers.set('Access-Control-Allow-Origin', '*');
    response.headers.set('Access-Control-Allow-Headers', '*');
    response.headers.set('Access-Control-Allow-Methods', 'GET, OPTIONS');
  }

  String _styleJson() {
    final url = baseUrl;
    return '{"version":8,"name":"AgriVyaan Explorer",'
        '"sources":{'
        '"sat":{"type":"raster","tiles":["$url/tiles/sat/{z}/{x}/{y}.png"],'
        '"tileSize":256,"minzoom":0,"maxzoom":19,'
        '"attribution":"Imagery (c) Esri, Maxar, Earthstar Geographics"},'
        '"labels":{"type":"raster","tiles":["$url/tiles/labels/{z}/{x}/{y}.png"],'
        '"tileSize":256,"minzoom":0,"maxzoom":19},'
        '"osm":{"type":"raster","tiles":["$url/tiles/osm/{z}/{x}/{y}.png"],'
        '"tileSize":256,"minzoom":0,"maxzoom":19,'
        '"attribution":"(c) OpenStreetMap contributors"}'
        '},'
        '"layers":['
        '{"id":"bg","type":"background","paint":{"background-color":"#0b1b2b"}},'
        '{"id":"sat","type":"raster","source":"sat"},'
        '{"id":"labels","type":"raster","source":"labels",'
        '"paint":{"raster-opacity":0.95}},'
        '{"id":"osm","type":"raster","source":"osm","layout":{"visibility":"none"}}'
        ']}';
  }

  ExplorerBounds _expand(ExplorerBounds b, double factor) {
    final latPad = math.max((b.north - b.south) * factor, 0.0004);
    final lngPad = math.max((b.east - b.west) * factor, 0.0004);
    return ExplorerBounds(
      south: b.south - latPad,
      west: b.west - lngPad,
      north: b.north + latPad,
      east: b.east + lngPad,
    );
  }

  int _lonToTileX(double lon, int zoom) =>
      ((lon + 180) / 360 * (1 << zoom)).floor();

  int _latToTileY(double lat, int zoom) {
    final rad = lat * math.pi / 180;
    return ((1 -
                math.log(math.tan(rad) + 1 / math.cos(rad)) / math.pi) /
            2 *
            (1 << zoom))
        .floor();
  }

  bool _isImage(List<int> bytes) {
    if (bytes.length < 8) return false;
    final isPng = bytes[0] == 0x89 &&
        bytes[1] == 0x50 &&
        bytes[2] == 0x4E &&
        bytes[3] == 0x47;
    final isJpeg = bytes[0] == 0xFF && bytes[1] == 0xD8;
    return isPng || isJpeg;
  }
}

class _TileSource {
  final String id;
  final String urlTemplate;
  final int maxZoom;
  final List<String> fallbackUrlTemplates;

  const _TileSource({
    required this.id,
    required this.urlTemplate,
    required this.maxZoom,
    this.fallbackUrlTemplates = const [],
  });
}
