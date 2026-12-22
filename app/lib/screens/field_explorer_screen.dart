import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:geolocator/geolocator.dart';
import 'package:webview_flutter/webview_flutter.dart';

import '../models/field_explorer_models.dart';
import '../services/explorer_storage_service.dart';
import '../services/explorer_sync_service.dart';
import '../services/explorer_tile_server.dart';
import '../services/kml_service.dart';
import '../utils/app_theme.dart';
import 'field_navigation_screen.dart';
import 'field_node_editor_screen.dart';

/// Offline Field Explorer: KML boundaries on satellite imagery, farmer notes,
/// suspicious/water area highlighting and straight-line GPS navigation.
class FieldExplorerScreen extends StatefulWidget {
  const FieldExplorerScreen({super.key, this.initialFieldId});

  final String? initialFieldId;

  @override
  State<FieldExplorerScreen> createState() => _FieldExplorerScreenState();
}

class _FieldExplorerScreenState extends State<FieldExplorerScreen> {
  final ExplorerStorageService _storage = ExplorerStorageService();
  final ExplorerTileServer _tileServer = ExplorerTileServer();
  late final ExplorerSyncService _syncService = ExplorerSyncService(_storage);

  WebViewController? _mapController;
  StreamSubscription<Position>? _positionSubscription;

  List<ExplorerField> _fields = [];
  ExplorerField? _selectedField;
  List<ExplorerNode> _nodes = [];
  Map<String, int> _counts = {};
  Map<String, int> _cacheStats = {'files': 0, 'bytes': 0};
  DateTime? _lastSync;

  bool _booting = true;
  bool _mapReady = false;
  bool _addMode = false;
  bool _gpsOn = false;
  bool _offlineReady = false;
  bool _syncing = false;
  bool _downloading = false;
  bool _preferAcres = true;
  String? _error;
  String? _mapError;
  Position? _position;
  String? _lastFittedFieldId;

  final Map<String, bool> _layers = {
    'boundary': true,
    'corners': true,
    'nodes': true,
    'suspicious': true,
    'water': true,
    'healthy': true,
    'custom': true,
    'labels': true,
  };
  String _baseMode = 'satellite';

  @override
  void initState() {
    super.initState();
    _bootstrap();
  }

  @override
  void dispose() {
    _positionSubscription?.cancel();
    _tileServer.stop();
    super.dispose();
  }

  // ---------------------------------------------------------------------------
  // Boot + data
  // ---------------------------------------------------------------------------

  Future<void> _bootstrap() async {
    setState(() {
      _booting = true;
      _error = null;
    });
    try {
      await _storage.initialise();
      await _tileServer.start();
      await _loadFields(selectInitial: true);
      await _refreshCacheStats();
      _createMapController();
      unawaited(_syncService.sync().then((result) {
        if (!mounted) return;
        if (result.success) _loadFields(selectInitial: false);
        if (mounted) setState(() => _lastSync = DateTime.now());
      }));
      if (mounted) setState(() => _booting = false);
    } catch (error) {
      if (mounted) {
        setState(() {
          _booting = false;
          _error = 'Could not open the field explorer: $error';
        });
      }
    }
  }

  Future<void> _loadFields({required bool selectInitial}) async {
    final fields = await _storage.getFields();
    ExplorerField? selected;
    if (fields.isNotEmpty) {
      final wantedId = selectInitial
          ? (widget.initialFieldId ??
              (_selectedField?.id ?? fields.first.id))
          : (_selectedField?.id ?? fields.first.id);
      selected = fields.firstWhere(
        (f) => f.id == wantedId,
        orElse: () => fields.first,
      );
    }
    final nodes = selected == null
        ? <ExplorerNode>[]
        : await _storage.getNodes(selected.id);
    final counts = selected == null
        ? <String, int>{}
        : await _storage.nodeCounts(selected.id);
    final lastSync = await _storage.lastSyncedAt();
    if (!mounted) return;
    setState(() {
      _fields = fields;
      _selectedField = selected;
      _nodes = nodes;
      _counts = counts;
      _lastSync = lastSync;
    });
    _pushMapData();
  }

  Future<void> _refreshCacheStats() async {
    final stats = await _tileServer.cacheStats();
    if (!mounted) return;
    setState(() {
      _cacheStats = stats;
      _offlineReady = (stats['files'] ?? 0) > 24;
    });
  }

  void _createMapController() {
    _mapController = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0xFF071726))
      ..addJavaScriptChannel(
        'ExplorerBridge',
        onMessageReceived: (message) => _onBridgeMessage(message.message),
      )
      ..setNavigationDelegate(NavigationDelegate(
        onWebResourceError: (error) {
          if (error.isForMainFrame == true && mounted) {
            setState(() => _mapError = error.description);
          }
        },
      ))
      ..loadRequest(Uri.parse('${_tileServer.baseUrl}/map'));
  }

  // ---------------------------------------------------------------------------
  // Map bridge
  // ---------------------------------------------------------------------------

  void _onBridgeMessage(String raw) {
    Map<String, dynamic> data;
    try {
      data = Map<String, dynamic>.from(jsonDecode(raw) as Map);
    } catch (_) {
      return;
    }
    switch (data['type']) {
      case 'ready':
        if (!mounted) return;
        setState(() => _mapReady = true);
        _pushMapData();
        _sendLayers();
        _sendBaseMode();
        break;
      case 'mapError':
        if (mounted && _mapError == null) {
          setState(() => _mapError = '${data['message']}');
        }
        break;
      case 'mapTap':
        final lat = (data['lat'] as num).toDouble();
        final lng = (data['lng'] as num).toDouble();
        _handleMapTap(ExplorerLatLng(lat, lng));
        break;
      case 'nodeTap':
        final node = _nodes.where((n) => n.id == '${data['id']}').firstOrNull;
        if (node != null) _showNodeActions(node);
        break;
      case 'cornerTap':
        final position = ExplorerLatLng(
          (data['lat'] as num).toDouble(),
          (data['lng'] as num).toDouble(),
        );
        _showLocationActions(
          position,
          title: '${data['name'] ?? 'Field corner'}',
          subtitle: _selectedField?.name ?? 'Field corner',
        );
        break;
      case 'fieldTap':
        final field = _fields.where((f) => f.id == '${data['id']}').firstOrNull;
        if (field != null) _selectField(field);
        break;
    }
  }

  void _pushMapData() {
    if (!_mapReady) return;
    final field = _selectedField;
    // Show only the selected crop/field area on the map, not every imported
    // boundary. This keeps the crop view focused and highlights what matters.
    final visibleFields = field == null ? <ExplorerField>[] : [field];
    final fieldsJson = visibleFields
        .map((f) => {
              'id': f.id,
              'name': f.name,
              'acres': f.acres,
              'centroid': f.centroid.toJson(),
              'boundary': f.boundary.map((p) => p.toJson()).toList(),
              'corners': f.corners
                  .map((c) => {
                        'name': c.name,
                        'position': c.position.toJson(),
                      })
                  .toList(),
            })
        .toList();
    final nodesJson = _nodes
        .map((n) => {
              'id': n.id,
              'name': n.name,
              'category': n.category.name,
              'group': n.category.group,
              'color': _hex(n.category.color),
              'isArea': n.category.isArea,
              'lng': n.position.lng,
              'lat': n.position.lat,
              'radius': n.radiusM,
            })
        .toList();
    _runJs('explorerApi.setFields(${jsonEncode(fieldsJson)});');
    _runJs('explorerApi.setNodes(${jsonEncode(nodesJson)});');
    if (field != null && field.id != _lastFittedFieldId) {
      _lastFittedFieldId = field.id;
      _runJs('explorerApi.fitField(${jsonEncode(field.id)});');
    }
    if (_position != null) _pushPosition(_position!);
  }

  void _sendLayers() {
    _layers.forEach((key, value) {
      _runJs('explorerApi.setLayer(${jsonEncode(key)}, $value);');
    });
  }

  void _sendBaseMode() {
    _runJs('explorerApi.setBase(${jsonEncode(_baseMode)});');
  }

  void _runJs(String script) {
    final controller = _mapController;
    if (!_mapReady || controller == null) return;
    controller.runJavaScript(script).catchError((_) {});
  }

  String _hex(Color color) {
    final value = color.toARGB32();
    return '#${(value & 0xFFFFFF).toRadixString(16).padLeft(6, '0')}';
  }

  // ---------------------------------------------------------------------------
  // Selection + notes
  // ---------------------------------------------------------------------------

  Future<void> _selectField(ExplorerField field) async {
    if (_selectedField?.id == field.id) {
      _runJs('explorerApi.fitField(${jsonEncode(field.id)});');
      return;
    }
    final nodes = await _storage.getNodes(field.id);
    final counts = await _storage.nodeCounts(field.id);
    if (!mounted) return;
    setState(() {
      _selectedField = field;
      _nodes = nodes;
      _counts = counts;
    });
    _runJs('explorerApi.fitField(${jsonEncode(field.id)});');
    _pushMapData();
  }

  void _setAddMode(bool enabled) {
    setState(() => _addMode = enabled);
    _runJs('explorerApi.setEditing($enabled);');
    if (enabled) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Tap the map where you want to add the note.'),
          duration: Duration(seconds: 4),
        ),
      );
    }
  }

  void _handleMapTap(ExplorerLatLng position) {
    if (_addMode) {
      _setAddMode(false);
      _openNodeEditor(position);
      return;
    }
    _showLocationActions(
      position,
      title: 'Point on map',
      subtitle: _selectedField?.name ?? 'Field',
    );
  }

  Future<void> _openNodeEditor(
    ExplorerLatLng position, {
    ExplorerNode? node,
    NodeCategory category = NodeCategory.suspicious,
  }) async {
    final field = _selectedField;
    if (field == null) return;
    _setAddMode(false);
    final result = await Navigator.push<Object?>(
      context,
      MaterialPageRoute(
        builder: (_) => FieldNodeEditorScreen(
          field: field,
          node: node,
          initialLocation: position,
          initialCategory: category,
        ),
      ),
    );
    if (!mounted || result == null) return;
    if (result == 'delete' && node != null) {
      await _storage.deleteNode(node.id);
      await _afterNodeChange(snack: 'Note deleted.');
      return;
    }
    if (result is ExplorerNode) {
      await _storage.saveNode(result);
      await _afterNodeChange(
        snack: node == null ? 'Note saved on this phone.' : 'Note updated.',
      );
    }
  }

  Future<void> _afterNodeChange({String? snack}) async {
    final field = _selectedField;
    if (field == null) return;
    final nodes = await _storage.getNodes(field.id);
    final counts = await _storage.nodeCounts(field.id);
    if (!mounted) return;
    setState(() {
      _nodes = nodes;
      _counts = counts;
    });
    _pushMapData();
    if (snack != null) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(snack)));
    }
    unawaited(_syncService.sync(force: true).then((_) {
      if (mounted) _loadFields(selectInitial: false);
    }));
  }

  Future<void> _deleteNode(ExplorerNode node) async {
    final confirmed = await _confirm(
      title: 'Delete this note?',
      body: 'The note and its photo link will be removed from this phone.',
    );
    if (!confirmed) return;
    await _storage.deleteNode(node.id);
    await _afterNodeChange(snack: 'Note deleted.');
  }

  Future<bool> _confirm({required String title, required String body}) async {
    final result = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(title),
        content: Text(body),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    return result ?? false;
  }

  // ---------------------------------------------------------------------------
  // Location + navigation
  // ---------------------------------------------------------------------------

  Future<void> _toggleLocation() async {
    if (_gpsOn) {
      await _positionSubscription?.cancel();
      _positionSubscription = null;
      if (!mounted) return;
      setState(() {
        _gpsOn = false;
        _position = null;
      });
      return;
    }
    await _startLocation();
  }

  Future<void> _startLocation() async {
    try {
      final serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) {
        _showMessage('Turn on phone location (GPS) to show your position.');
        return;
      }
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }
      if (permission == LocationPermission.denied ||
          permission == LocationPermission.deniedForever) {
        _showMessage(
          'Location permission is off. The map and field notes still work.',
        );
        return;
      }
      await _positionSubscription?.cancel();
      _positionSubscription = Geolocator.getPositionStream(
        locationSettings: AndroidSettings(
          accuracy: LocationAccuracy.high,
          distanceFilter: 2,
          intervalDuration: const Duration(seconds: 2),
        ),
      ).listen((position) {
        if (!mounted) return;
        setState(() {
          _position = position;
          _gpsOn = true;
        });
        _pushPosition(position);
      });
      final position = await Geolocator.getCurrentPosition(
        desiredAccuracy: LocationAccuracy.high,
        timeLimit: const Duration(seconds: 25),
      );
      if (!mounted) return;
      setState(() {
        _position = position;
        _gpsOn = true;
      });
      _pushPosition(position);
      _runJs(
        'explorerApi.zoomTo(${position.latitude}, ${position.longitude}, 18);',
      );
    } catch (_) {
      _showMessage('Could not get a GPS fix. Move to open sky and try again.');
    }
  }

  void _pushPosition(Position position) {
    final heading = position.heading >= 0 ? position.heading : 0;
    _runJs(
      'explorerApi.setUser(${position.latitude}, ${position.longitude}, '
      '${position.accuracy}, $heading);',
    );
  }

  Future<void> _navigateTo(
    ExplorerLatLng target,
    String name, {
    bool isArea = false,
  }) async {
    final field = _selectedField;
    _runJs(
      'explorerApi.setDestination(${target.lat}, ${target.lng}, ${jsonEncode(name)});',
    );
    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => FieldNavigationScreen(
          targetName: name,
          target: target,
          field: field,
          isArea: isArea,
        ),
      ),
    );
  }

  // ---------------------------------------------------------------------------
  // Import + rename + sync
  // ---------------------------------------------------------------------------

  Future<void> _importKml() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['kml'],
        withData: true,
      );
      if (result == null || result.files.isEmpty) return;
      final file = result.files.single;
      final text = file.bytes != null
          ? utf8.decode(file.bytes!, allowMalformed: true)
          : await File(file.path!).readAsString();
      final import = await _storage.importKmlText(
        text,
        sourceName: file.name,
      );
      _showMessage(
        'Imported ${import.fields.length} field boundary '
        '${import.fields.length == 1 ? '' : 'ies'} from ${import.documentName}.',
      );
      await _loadFields(selectInitial: false);
    } on KmlParseException catch (error) {
      _showMessage(error.message);
    } catch (_) {
      _showMessage('Could not read that KML file.');
    }
  }

  Future<void> _reimportBundledKml() async {
    try {
      final result = await _storage.importBundledKmlIfNeeded(force: true);
      _showMessage(result == null
          ? 'Bundled Crop.kml is already up to date.'
          : 'Re-imported ${result.documentName}.');
      await _loadFields(selectInitial: false);
    } catch (error) {
      _showMessage('Could not import the bundled KML: $error');
    }
  }

  Future<void> _renameField() async {
    final field = _selectedField;
    if (field == null) return;
    final controller = TextEditingController(text: field.name);
    final name = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Field name'),
        content: TextField(
          controller: controller,
          autofocus: true,
          textCapitalization: TextCapitalization.sentences,
          decoration: const InputDecoration(hintText: 'Example: North potato plot'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, controller.text.trim()),
            child: const Text('Save'),
          ),
        ],
      ),
    );
    controller.dispose();
    if (name == null || name.isEmpty) return;
    final updated = field.copyWith(
      name: name,
      updatedAt: DateTime.now(),
      syncState: 'pending',
    );
    await _storage.saveField(updated);
    await _loadFields(selectInitial: false);
    _showMessage('Field renamed.');
  }

  Future<void> _syncNow() async {
    if (_syncing) return;
    setState(() => _syncing = true);
    final result = await _syncService.sync(force: true);
    if (!mounted) return;
    setState(() => _syncing = false);
    if (result.message != null) _showMessage(result.message!);
    await _loadFields(selectInitial: false);
  }

  void _showMessage(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  // ---------------------------------------------------------------------------
  // Offline maps
  // ---------------------------------------------------------------------------

  Future<void> _openOfflineSheet() async {
    final field = _selectedField;
    if (field == null) {
      _showMessage('Import a KML field first.');
      return;
    }
    await _refreshCacheStats();
    if (!mounted) return;
    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
      ),
      builder: (context) => StatefulBuilder(
        builder: (context, setSheetState) {
          final files = _cacheStats['files'] ?? 0;
          final bytes = _cacheStats['bytes'] ?? 0;
          return Padding(
            padding: EdgeInsets.fromLTRB(
              18,
              18,
              18,
              18 + MediaQuery.of(context).padding.bottom,
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(Icons.download_for_offline_rounded,
                        color: AppTheme.primaryBlue),
                    const SizedBox(width: 8),
                    const Expanded(
                      child: Text(
                        'Offline satellite map',
                        style: TextStyle(
                          fontWeight: FontWeight.w800,
                          fontSize: 17,
                          color: Color(0xFF12325B),
                        ),
                      ),
                    ),
                    IconButton(
                      onPressed: () => Navigator.pop(context),
                      icon: const Icon(Icons.close_rounded),
                    ),
                  ],
                ),
                Text(
                  'Download satellite tiles for ${field.name} so the map and '
                  'your notes work with no internet.',
                  style: TextStyle(fontSize: 12, color: Colors.blueGrey.shade700),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: _statBox(
                        '${_formatBytes(bytes)}',
                        'Downloaded',
                        Icons.sd_storage_rounded,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: _statBox(
                        '$files',
                        'Map tiles',
                        Icons.grid_view_rounded,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0xFFEAF2FF),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(Icons.info_outline_rounded,
                          size: 17, color: AppTheme.primaryBlue),
                      SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Satellite imagery is downloaded for zoom 15 to 18 '
                          'around this field. New fields need their own download. '
                          'Imagery is not owned by AgriVyaan.',
                          style: TextStyle(fontSize: 11, height: 1.4),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                FilledButton.icon(
                  onPressed: _downloading
                      ? null
                      : () async {
                          Navigator.pop(context);
                          await _downloadOffline(field);
                        },
                  icon: const Icon(Icons.download_rounded),
                  label: const Text('Download this field'),
                  style: FilledButton.styleFrom(
                    minimumSize: const Size.fromHeight(48),
                    backgroundColor: AppTheme.primaryBlue,
                  ),
                ),
                const SizedBox(height: 8),
                OutlinedButton.icon(
                  onPressed: () async {
                    await _tileServer.clearCache();
                    await _refreshCacheStats();
                    if (context.mounted) setSheetState(() {});
                    _showMessage('Downloaded map tiles deleted.');
                  },
                  icon: const Icon(Icons.delete_sweep_outlined),
                  label: const Text('Delete downloaded maps'),
                  style: OutlinedButton.styleFrom(
                    minimumSize: const Size.fromHeight(46),
                    foregroundColor: const Color(0xFFB3261E),
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  Future<void> _downloadOffline(ExplorerField field) async {
    final estimate = await _tileServer.estimateTiles(field.bounds.padded(0.1));
    if (!mounted) return;
    final start = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Download offline map?'),
        content: Text(
          'About $estimate satellite tiles will be saved on this phone. '
          'Use Wi-Fi if possible. You can leave the screen while it downloads? '
          'No, keep this screen open until it finishes.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Download'),
          ),
        ],
      ),
    );
    if (start != true || !mounted) return;

    var done = 0;
    var total = estimate;
    setState(() => _downloading = true);
    late StateSetter updateDialog;
    var dialogOpen = true;
    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (context) => StatefulBuilder(
        builder: (context, setDialogState) {
          updateDialog = setDialogState;
          final progress = total == 0 ? 0.0 : done / total;
          return AlertDialog(
            title: const Text('Saving map for offline use'),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                LinearProgressIndicator(value: progress),
                const SizedBox(height: 10),
                Text('$done of $total tiles'),
                const SizedBox(height: 6),
                const Text(
                  'Keep this screen open. You can still use the field once this finishes.',
                  style: TextStyle(fontSize: 11),
                ),
              ],
            ),
          );
        },
      ),
    ).whenComplete(() => dialogOpen = false);

    try {
      await _tileServer.downloadArea(
        field.bounds,
        minZoom: 15,
        maxZoom: 18,
        includeStreets: false,
        onProgress: (value, count) {
          done = value;
          total = count;
          if (mounted && dialogOpen) updateDialog(() {});
        },
      );
    } finally {
      if (mounted && dialogOpen) Navigator.of(context, rootNavigator: true).pop();
      if (mounted) setState(() => _downloading = false);
      await _refreshCacheStats();
      _showMessage('Offline map ready for ${field.name}.');
    }
  }

  // ---------------------------------------------------------------------------
  // Sheets
  // ---------------------------------------------------------------------------

  void _showLocationActions(
    ExplorerLatLng position, {
    required String title,
    required String subtitle,
  }) {
    if (_selectedField == null) {
      _showMessage('Import a KML field first.');
      return;
    }
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
      ),
      builder: (context) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Center(
                child: Container(
                  width: 36,
                  height: 4,
                  decoration: BoxDecoration(
                    color: Colors.grey.shade300,
                    borderRadius: BorderRadius.circular(4),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              Text(
                title,
                style: const TextStyle(
                  fontWeight: FontWeight.w800,
                  fontSize: 16,
                  color: Color(0xFF12325B),
                ),
              ),
              Text(
                '$subtitle · ${position.lat.toStringAsFixed(5)}, ${position.lng.toStringAsFixed(5)}',
                style: TextStyle(fontSize: 11, color: Colors.blueGrey.shade600),
              ),
              const SizedBox(height: 14),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: NodeCategory.values
                    .map((category) => ActionChip(
                          avatar: Icon(category.icon,
                              size: 17, color: category.color),
                          label: Text(category.shortLabel),
                          onPressed: () {
                            Navigator.pop(context);
                            _openNodeEditor(position, category: category);
                          },
                        ))
                    .toList(),
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () {
                        Navigator.pop(context);
                        _navigateTo(position, title, isArea: true);
                      },
                      icon: const Icon(Icons.navigation_rounded, size: 18),
                      label: const Text('Walk here'),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: FilledButton.icon(
                      onPressed: () {
                        Navigator.pop(context);
                        _openNodeEditor(position);
                      },
                      icon: const Icon(Icons.add_location_alt_outlined, size: 18),
                      label: const Text('Add note'),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  void _showNodeActions(ExplorerNode node) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
      ),
      builder: (context) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(18, 14, 18, 18),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    width: 42,
                    height: 42,
                    decoration: BoxDecoration(
                      color: node.category.color.withValues(alpha: 0.15),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Icon(node.category.icon, color: node.category.color),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          node.name,
                          style: const TextStyle(
                            fontWeight: FontWeight.w800,
                            fontSize: 16,
                          ),
                        ),
                        Text(
                          '${node.category.label} · '
                          '${_relativeTime(node.updatedAt)} · saved on phone',
                          style: TextStyle(
                            fontSize: 10,
                            color: Colors.blueGrey.shade600,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              if (node.description != null &&
                  node.description!.trim().isNotEmpty) ...[
                const SizedBox(height: 12),
                Text(
                  node.description!,
                  style: const TextStyle(fontSize: 13, height: 1.4),
                ),
              ],
              if (node.photoPath != null) ...[
                const SizedBox(height: 12),
                ClipRRect(
                  borderRadius: BorderRadius.circular(12),
                  child: Image.file(
                    File(node.photoPath!),
                    height: 140,
                    width: double.infinity,
                    fit: BoxFit.cover,
                    errorBuilder: (_, __, ___) => const SizedBox.shrink(),
                  ),
                ),
              ],
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: FilledButton.icon(
                      onPressed: () {
                        Navigator.pop(context);
                        _navigateTo(
                          node.position,
                          node.name,
                          isArea: node.category.isArea,
                        );
                      },
                      icon: const Icon(Icons.navigation_rounded, size: 18),
                      label: const Text('Walk here'),
                      style: FilledButton.styleFrom(
                        backgroundColor: AppTheme.primaryBlue,
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () {
                        Navigator.pop(context);
                        _openNodeEditor(
                          node.position,
                          node: node,
                          category: node.category,
                        );
                      },
                      icon: const Icon(Icons.edit_outlined, size: 18),
                      label: const Text('Edit'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Row(
                children: [
                  TextButton.icon(
                    onPressed: () {
                      Navigator.pop(context);
                      _runJs(
                        'explorerApi.zoomTo(${node.position.lat}, ${node.position.lng}, 19);',
                      );
                    },
                    icon: const Icon(Icons.center_focus_strong_rounded, size: 18),
                    label: const Text('Show on map'),
                  ),
                  const Spacer(),
                  TextButton.icon(
                    onPressed: () {
                      Navigator.pop(context);
                      _deleteNode(node);
                    },
                    icon: const Icon(Icons.delete_outline_rounded,
                        size: 18, color: Color(0xFFB3261E)),
                    label: const Text(
                      'Delete',
                      style: TextStyle(color: Color(0xFFB3261E)),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  void _showNodesSheet() {
    final field = _selectedField;
    if (field == null) return;
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
      ),
      builder: (context) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.62,
        minChildSize: 0.35,
        maxChildSize: 0.92,
        builder: (context, scrollController) => Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(18, 14, 12, 6),
              child: Row(
                children: [
                  const Icon(Icons.push_pin_rounded,
                      color: AppTheme.primaryBlue),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Field notes · ${field.name}',
                      style: const TextStyle(
                        fontWeight: FontWeight.w800,
                        fontSize: 16,
                      ),
                    ),
                  ),
                  TextButton.icon(
                    onPressed: () {
                      Navigator.pop(context);
                      _setAddMode(true);
                    },
                    icon: const Icon(Icons.add_location_alt_outlined, size: 18),
                    label: const Text('Add'),
                  ),
                ],
              ),
            ),
            Expanded(
              child: _nodes.isEmpty
                  ? Center(
                      child: Padding(
                        padding: const EdgeInsets.all(24),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(Icons.map_outlined,
                                size: 42, color: Colors.blueGrey.shade300),
                            const SizedBox(height: 10),
                            const Text(
                              'No field notes yet',
                              style: TextStyle(fontWeight: FontWeight.w700),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              'Add a suspicious area, water patch or a healthy '
                              'spot from the map. Notes work offline.',
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                fontSize: 12,
                                color: Colors.blueGrey.shade600,
                              ),
                            ),
                          ],
                        ),
                      ),
                    )
                  : ListView.separated(
                      controller: scrollController,
                      padding: const EdgeInsets.fromLTRB(14, 4, 14, 24),
                      itemCount: _nodes.length,
                      separatorBuilder: (_, __) => const SizedBox(height: 6),
                      itemBuilder: (context, index) {
                        final node = _nodes[index];
                        return Card(
                          elevation: 0,
                          margin: EdgeInsets.zero,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                            side: BorderSide(color: Colors.grey.shade200),
                          ),
                          child: ListTile(
                            leading: CircleAvatar(
                              backgroundColor:
                                  node.category.color.withValues(alpha: 0.14),
                              child: Icon(
                                node.category.icon,
                                color: node.category.color,
                                size: 20,
                              ),
                            ),
                            title: Text(
                              node.name,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style:
                                  const TextStyle(fontWeight: FontWeight.w700),
                            ),
                            subtitle: Text(
                              '${node.category.label} · '
                              '${_relativeTime(node.updatedAt)}',
                              style: const TextStyle(fontSize: 11),
                            ),
                            trailing: IconButton(
                              tooltip: 'Walk here',
                              onPressed: () {
                                Navigator.pop(context);
                                _navigateTo(
                                  node.position,
                                  node.name,
                                  isArea: node.category.isArea,
                                );
                              },
                              icon: const Icon(Icons.navigation_rounded),
                            ),
                            onTap: () {
                              Navigator.pop(context);
                              _showNodeActions(node);
                            },
                          ),
                        );
                      },
                    ),
            ),
          ],
        ),
      ),
    );
  }

  void _showLayersSheet() {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
      ),
      builder: (context) => StatefulBuilder(
        builder: (context, setSheetState) {
          final entries = <String, String>{
            'boundary': 'Field boundary',
            'corners': 'Field corners',
            'labels': 'Field names',
            'nodes': 'All notes',
            'suspicious': 'Suspicious areas',
            'water': 'Water / logging',
            'healthy': 'Healthy spots',
            'custom': 'Custom notes',
          };
          return SafeArea(
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(18, 14, 18, 18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Row(
                    children: [
                      Icon(Icons.layers_rounded, color: AppTheme.primaryBlue),
                      SizedBox(width: 8),
                      Text(
                        'Map layers',
                        style: TextStyle(
                          fontWeight: FontWeight.w800,
                          fontSize: 17,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  SegmentedButton<String>(
                    segments: const [
                      ButtonSegment(
                        value: 'satellite',
                        icon: Icon(Icons.satellite_alt_rounded, size: 18),
                        label: Text('Satellite'),
                      ),
                      ButtonSegment(
                        value: 'streets',
                        icon: Icon(Icons.map_outlined, size: 18),
                        label: Text('Streets'),
                      ),
                    ],
                    selected: {_baseMode},
                    onSelectionChanged: (value) {
                      setState(() => _baseMode = value.first);
                      _sendBaseMode();
                      setSheetState(() {});
                    },
                  ),
                  const SizedBox(height: 10),
                  ...entries.entries.map((entry) => SwitchListTile(
                        contentPadding: EdgeInsets.zero,
                        dense: true,
                        title: Text(
                          entry.value,
                          style: const TextStyle(fontSize: 13),
                        ),
                        value: _layers[entry.key] ?? true,
                        activeColor: AppTheme.primaryBlue,
                        onChanged: (value) {
                          setState(() => _layers[entry.key] = value);
                          _runJs(
                            'explorerApi.setLayer(${jsonEncode(entry.key)}, $value);',
                          );
                          setSheetState(() {});
                        },
                      )),
                  const Divider(),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    dense: true,
                    title: const Text(
                      'Use internet for missing tiles',
                      style: TextStyle(fontSize: 13),
                    ),
                    subtitle: const Text(
                      'Turn off to stay fully offline. Downloaded tiles still show.',
                      style: TextStyle(fontSize: 10),
                    ),
                    value: _tileServer.allowNetwork,
                    onChanged: (value) {
                      _tileServer.allowNetwork = value;
                      setSheetState(() {});
                    },
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Map data © Esri, Maxar, Earthstar Geographics. '
                    'Satellite imagery is a guide; boundaries and notes are not '
                    'surveyed measurements.',
                    style: TextStyle(
                      fontSize: 10,
                      color: Colors.blueGrey.shade600,
                    ),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  // ---------------------------------------------------------------------------
  // Build
  // ---------------------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    final field = _selectedField;
    return Scaffold(
      backgroundColor: const Color(0xFF071726),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF12325B),
        elevation: 0,
        titleSpacing: 0,
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Field Explorer',
              style: TextStyle(fontWeight: FontWeight.w800, fontSize: 18),
            ),
            Text(
              _booting
                  ? 'Opening offline map…'
                  : field == null
                      ? 'No field imported'
                      : '${field.name} · ${formatArea(field.acres, field.hectares, preferAcres: _preferAcres)}',
              style: TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.w500,
                color: Colors.blueGrey.shade600,
              ),
            ),
          ],
        ),
        actions: [
          if (_advanceCount > 0)
            IconButton(
              tooltip: '$_advanceCount change(s) waiting to sync',
              onPressed: _syncing ? null : _syncNow,
              icon: _syncing
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.cloud_upload_outlined),
            ),
          IconButton(
            tooltip: 'Layers',
            onPressed: _showLayersSheet,
            icon: const Icon(Icons.layers_outlined),
          ),
          PopupMenuButton<String>(
            onSelected: (value) async {
              switch (value) {
                case 'import':
                  await _importKml();
                  break;
                case 'bundled':
                  await _reimportBundledKml();
                  break;
                case 'offline':
                  await _openOfflineSheet();
                  break;
                case 'rename':
                  await _renameField();
                  break;
                case 'notes':
                  _showNodesSheet();
                  break;
                case 'sync':
                  await _syncNow();
                  break;
              }
            },
            itemBuilder: (context) => const [
              PopupMenuItem(
                value: 'import',
                child: Text('Import another KML'),
              ),
              PopupMenuItem(
                value: 'bundled',
                child: Text('Re-import bundled Crop.kml'),
              ),
              PopupMenuItem(
                value: 'offline',
                child: Text('Offline map download'),
              ),
              PopupMenuItem(
                value: 'notes',
                child: Text('Field notes list'),
              ),
              PopupMenuItem(
                value: 'rename',
                child: Text('Rename field'),
              ),
              PopupMenuItem(
                value: 'sync',
                child: Text('Sync now'),
              ),
            ],
          ),
        ],
      ),
      body: _booting
          ? const Center(child: CircularProgressIndicator())
          : Stack(
              children: [
                if (_mapController != null)
                  Positioned.fill(
                    child: WebViewWidget(
                      controller: _mapController!,
                    ),
                  )
                else
                  const ColoredBox(color: Color(0xFF071726)),
                if (_mapReady && _mapError == null)
                  const SizedBox.shrink(),
                Positioned(
                  top: 10,
                  left: 10,
                  right: 10,
                  child: Row(
                    children: [
                      _statusChip(
                        icon: _offlineReady
                            ? Icons.cloud_done_rounded
                            : Icons.cloud_off_rounded,
                        label: _offlineReady
                            ? 'Offline ready'
                            : 'Online tiles',
                        color: _offlineReady
                            ? const Color(0xFF66BB6A)
                            : const Color(0xFFFFB74D),
                      ),
                      const SizedBox(width: 6),
                      if (_gpsOn && _position != null)
                        _statusChip(
                          icon: Icons.gps_fixed_rounded,
                          label:
                              'GPS ±${_position!.accuracy.toStringAsFixed(0)} m',
                          color: _position!.accuracy > 20
                              ? const Color(0xFFFFB74D)
                              : const Color(0xFF4DD0E1),
                        )
                      else
                        _statusChip(
                          icon: Icons.gps_not_fixed_rounded,
                          label: 'GPS off',
                          color: Colors.white70,
                        ),
                      const Spacer(),
                      _statusChip(
                        icon: _syncing
                            ? Icons.sync_rounded
                            : Icons.phone_android_rounded,
                        label: _syncing
                            ? 'Syncing'
                            : _lastSync == null
                                ? 'Local only'
                                : 'Synced ${_relativeTime(_lastSync!)}',
                        color: const Color(0xFF90CAF9),
                      ),
                    ],
                  ),
                ),
                Positioned(
                  right: 10,
                  top: 58,
                  child: Column(
                    children: [
                      _mapButton(
                        icon: _gpsOn
                            ? Icons.gps_fixed_rounded
                            : Icons.gps_not_fixed_rounded,
                        tooltip: _gpsOn ? 'Hide my location' : 'Show my location',
                        color: _gpsOn
                            ? const Color(0xFF4DD0E1)
                            : Colors.white,
                        onTap: _toggleLocation,
                      ),
                      _mapButton(
                        icon: Icons.add_location_alt_rounded,
                        tooltip: _addMode
                            ? 'Cancel adding a note'
                            : 'Add a field note',
                        color: _addMode
                            ? const Color(0xFFFFB74D)
                            : Colors.white,
                        onTap: () => _setAddMode(!_addMode),
                      ),
                      _mapButton(
                        icon: Icons.push_pin_outlined,
                        tooltip: 'Field notes',
                        color: Colors.white,
                        onTap: _showNodesSheet,
                      ),
                      _mapButton(
                        icon: Icons.download_for_offline_outlined,
                        tooltip: 'Offline map',
                        color: Colors.white,
                        onTap: _openOfflineSheet,
                      ),
                      _mapButton(
                        icon: Icons.center_focus_strong_rounded,
                        tooltip: 'Fit field',
                        color: Colors.white,
                        onTap: () {
                          if (field != null) {
                            _runJs(
                              'explorerApi.fitField(${jsonEncode(field.id)});',
                            );
                          }
                        },
                      ),
                    ],
                  ),
                ),
                if (field == null && !_booting) _buildEmptyState(),
                if (_mapError != null)
                  Positioned(
                    left: 12,
                    right: 12,
                    bottom: 200,
                    child: _banner(
                      icon: Icons.wifi_off_rounded,
                      title: 'Map tiles are not loaded',
                      body:
                          'Your field boundary and notes still work. Download '
                          'offline tiles when you have internet.',
                      color: const Color(0xFFFFB74D),
                    ),
                  ),
                if (_error != null)
                  Positioned(
                    left: 12,
                    right: 12,
                    top: 100,
                    child: _banner(
                      icon: Icons.error_outline_rounded,
                      title: 'Something went wrong',
                      body: _error!,
                      color: const Color(0xFFEF9A9A),
                    ),
                  ),
                if (field != null)
                  DraggableScrollableSheet(
                    initialChildSize: 0.27,
                    minChildSize: 0.15,
                    maxChildSize: 0.72,
                    snap: true,
                    builder: (context, scrollController) => Container(
                      decoration: const BoxDecoration(
                        color: Colors.white,
                        borderRadius:
                            BorderRadius.vertical(top: Radius.circular(24)),
                        boxShadow: [
                          BoxShadow(
                            color: Color(0x33000000),
                            blurRadius: 15,
                            offset: Offset(0, -4),
                          ),
                        ],
                      ),
                      child: ListView(
                        controller: scrollController,
                        padding: const EdgeInsets.fromLTRB(18, 8, 18, 26),
                        children: [
                          Center(
                            child: Container(
                              width: 38,
                              height: 4,
                              decoration: BoxDecoration(
                                color: Colors.grey.shade300,
                                borderRadius: BorderRadius.circular(4),
                              ),
                            ),
                          ),
                          const SizedBox(height: 10),
                          if (_fields.length > 1)
                            DropdownButtonHideUnderline(
                              child: DropdownButton<String>(
                                value: field.id,
                                isExpanded: true,
                                items: _fields
                                    .map((f) => DropdownMenuItem(
                                          value: f.id,
                                          child: Text(
                                            f.name,
                                            overflow: TextOverflow.ellipsis,
                                          ),
                                        ))
                                    .toList(),
                                onChanged: (id) {
                                  final target =
                                      _fields.where((f) => f.id == id).firstOrNull;
                                  if (target != null) _selectField(target);
                                },
                              ),
                            ),
                          Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      field.name,
                                      style: const TextStyle(
                                        fontWeight: FontWeight.w800,
                                        fontSize: 20,
                                        color: Color(0xFF12325B),
                                      ),
                                    ),
                                    const SizedBox(height: 2),
                                    Text(
                                      '${field.corners.length} corners · '
                                      '${_nodes.length} notes · '
                                      'updated ${_relativeTime(field.updatedAt)}',
                                      style: TextStyle(
                                        fontSize: 11,
                                        color: Colors.blueGrey.shade600,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                              TextButton.icon(
                                onPressed: () {
                                  setState(() => _preferAcres = !_preferAcres);
                                },
                                icon: const Icon(Icons.swap_horiz_rounded,
                                    size: 18),
                                label: Text(
                                  formatArea(
                                    field.acres,
                                    field.hectares,
                                    preferAcres: _preferAcres,
                                  ),
                                  style: const TextStyle(
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 10),
                          Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: [
                              _countChip(
                                Icons.warning_amber_rounded,
                                'Suspicious',
                                _sum(['disease', 'pest', 'lowVegetation', 'suspicious']),
                                const Color(0xFFD81B60),
                              ),
                              _countChip(
                                Icons.water_drop_rounded,
                                'Water',
                                _counts['water'] ?? 0,
                                const Color(0xFF1E88E5),
                              ),
                              _countChip(
                                Icons.eco_rounded,
                                'Healthy',
                                _counts['healthy'] ?? 0,
                                const Color(0xFF43A047),
                              ),
                              _countChip(
                                Icons.push_pin_rounded,
                                'Notes',
                                _counts['custom'] ?? 0,
                                const Color(0xFF6D4C41),
                              ),
                            ],
                          ),
                          const SizedBox(height: 14),
                          Row(
                            children: [
                              Expanded(
                                child: FilledButton.icon(
                                  onPressed: () => _setAddMode(true),
                                  icon: const Icon(
                                      Icons.add_location_alt_outlined,
                                      size: 18),
                                  label: const Text('Add note'),
                                  style: FilledButton.styleFrom(
                                    minimumSize: const Size.fromHeight(46),
                                    backgroundColor: AppTheme.primaryBlue,
                                  ),
                                ),
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: OutlinedButton.icon(
                                  onPressed: _showNodesSheet,
                                  icon: const Icon(Icons.list_alt_rounded,
                                      size: 18),
                                  label: const Text('All notes'),
                                  style: OutlinedButton.styleFrom(
                                    minimumSize: const Size.fromHeight(46),
                                  ),
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 10),
                          Row(
                            children: [
                              Expanded(
                                child: TextButton.icon(
                                  onPressed: () => _navigateTo(
                                    field.centroid,
                                    '${field.name} centre',
                                  ),
                                  icon: const Icon(Icons.navigation_rounded,
                                      size: 18),
                                  label: const Text('Walk to field'),
                                ),
                              ),
                              Expanded(
                                child: TextButton.icon(
                                  onPressed: _openOfflineSheet,
                                  icon: const Icon(
                                      Icons.download_for_offline_outlined,
                                      size: 18),
                                  label: Text(_offlineReady
                                      ? 'Offline ready'
                                      : 'Download map'),
                                ),
                              ),
                            ],
                          ),
                          Text(
                            'Boundary from ${field.sourceName ?? 'KML'} · '
                            'area is calculated from the polygon, not surveyed. '
                            'Suspicious and water layers are your own notes, '
                            'not a diagnosis.',
                            style: TextStyle(
                              fontSize: 10,
                              height: 1.4,
                              color: Colors.blueGrey.shade500,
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

  // ---------------------------------------------------------------------------
  // Small UI helpers
  // ---------------------------------------------------------------------------

  int get _advanceCount => _fields.where((f) => f.syncState != 'synced').length +
      _nodes.where((n) => n.syncState != 'synced').length;

  int _sum(List<String> keys) =>
      keys.fold<int>(0, (total, key) => total + (_counts[key] ?? 0));

  Widget _statusChip({
    required IconData icon,
    required String label,
    required Color color,
  }) =>
      Container(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6),
        decoration: BoxDecoration(
          color: const Color(0xFF0B2C46).withValues(alpha: 0.9),
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: color.withValues(alpha: 0.45)),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 13, color: color),
            const SizedBox(width: 5),
            Text(
              label,
              style: TextStyle(
                color: color,
                fontSize: 10,
                fontWeight: FontWeight.w700,
              ),
            ),
          ],
        ),
      );

  Widget _mapButton({
    required IconData icon,
    required String tooltip,
    required Color color,
    required VoidCallback onTap,
  }) =>
      Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Material(
          color: const Color(0xFF0B2C46).withValues(alpha: 0.92),
          borderRadius: BorderRadius.circular(14),
          child: InkWell(
            borderRadius: BorderRadius.circular(14),
            onTap: onTap,
            child: Tooltip(
              message: tooltip,
              child: Padding(
                padding: const EdgeInsets.all(10),
                child: Icon(icon, color: color, size: 22),
              ),
            ),
          ),
        ),
      );

  Widget _countChip(
    IconData icon,
    String label,
    int count,
    Color color,
  ) =>
      Container(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.10),
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: color.withValues(alpha: 0.25)),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 14, color: color),
            const SizedBox(width: 5),
            Text(
              '$label $count',
              style: TextStyle(
                color: color,
                fontSize: 10,
                fontWeight: FontWeight.w700,
              ),
            ),
          ],
        ),
      );

  Widget _statBox(String value, String label, IconData icon) => Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: const Color(0xFFF4F8FD),
          borderRadius: BorderRadius.circular(12),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icon, size: 18, color: AppTheme.primaryBlue),
            const SizedBox(height: 6),
            Text(
              value,
              style: const TextStyle(
                fontWeight: FontWeight.w800,
                fontSize: 16,
              ),
            ),
            Text(
              label,
              style: TextStyle(
                fontSize: 10,
                color: Colors.blueGrey.shade600,
              ),
            ),
          ],
        ),
      );

  Widget _banner({
    required IconData icon,
    required String title,
    required String body,
    required Color color,
  }) =>
      Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: const Color(0xFF0B2C46).withValues(alpha: 0.95),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: color.withValues(alpha: 0.5)),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icon, color: color, size: 18),
            const SizedBox(width: 8),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: TextStyle(
                      color: color,
                      fontWeight: FontWeight.w800,
                      fontSize: 12,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    body,
                    style: const TextStyle(
                      color: Color(0xFFD3E9F2),
                      fontSize: 10,
                      height: 1.4,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      );

  Widget _buildEmptyState() => Positioned.fill(
        child: Container(
          color: const Color(0xFF071726).withValues(alpha: 0.72),
          alignment: Alignment.center,
          padding: const EdgeInsets.all(24),
          child: Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(20),
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.satellite_alt_rounded,
                    size: 44, color: AppTheme.primaryBlue),
                const SizedBox(height: 10),
                const Text(
                  'Import a field boundary',
                  style: TextStyle(
                    fontWeight: FontWeight.w800,
                    fontSize: 17,
                    color: Color(0xFF12325B),
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  'Your bundled Crop.kml should load on its own. You can also '
                  'import any KML exported from Google My Maps.',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    fontSize: 12,
                    color: Colors.blueGrey.shade700,
                  ),
                ),
                const SizedBox(height: 16),
                FilledButton.icon(
                  onPressed: _importKml,
                  icon: const Icon(Icons.upload_file_rounded),
                  label: const Text('Import KML'),
                ),
                const SizedBox(height: 8),
                TextButton(
                  onPressed: _bootstrap,
                  child: const Text('Retry bundled Crop.kml'),
                ),
              ],
            ),
          ),
        ),
      );

  String _relativeTime(DateTime time) {
    final diff = DateTime.now().difference(time);
    if (diff.inSeconds < 60) return 'just now';
    if (diff.inMinutes < 60) return '${diff.inMinutes}m ago';
    if (diff.inHours < 24) return '${diff.inHours}h ago';
    if (diff.inDays < 30) return '${diff.inDays}d ago';
    return '${time.day}/${time.month}/${time.year}';
  }

  String _formatBytes(int bytes) {
    if (bytes < 1024) return '$bytes B';
    if (bytes < 1024 * 1024) return '${(bytes / 1024).toStringAsFixed(0)} KB';
    return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MB';
  }
}
