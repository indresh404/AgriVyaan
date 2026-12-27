import 'dart:async';
import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

import '../models/field_explorer_models.dart';
import 'kml_service.dart';

/// Offline-first local store for imported fields and farmer notes.
///
/// The map and navigation keep working with no connection; every write is
/// tagged `pending` and later pushed by [ExplorerSyncService].
class ExplorerStorageService {
  ExplorerStorageService({KmlService kmlService = const KmlService()})
      : _kmlService = kmlService;

  final KmlService _kmlService;
  Database? _db;
  Future<Database>? _opening;

  static const String bundledKmlAsset = 'assets/Crop.kml';

  Future<Database> _database() {
    if (_db != null) return Future.value(_db);
    return _opening ??= _open();
  }

  Future<Database> _open() async {
    final directory = await getDatabasesPath();
    final path = p.join(directory, 'agrivyaan_field_explorer.db');
    final db = await openDatabase(
      path,
      version: 1,
      onCreate: (db, version) async {
        await db.execute('''
          CREATE TABLE IF NOT EXISTS explorer_fields (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            crop_name TEXT,
            area_m2 REAL NOT NULL DEFAULT 0,
            boundary_json TEXT NOT NULL,
            corners_json TEXT NOT NULL,
            source_name TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            sync_state TEXT NOT NULL DEFAULT 'pending'
          )
        ''');
        await db.execute('''
          CREATE TABLE IF NOT EXISTS explorer_nodes (
            id TEXT PRIMARY KEY,
            field_id TEXT NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            radius_m REAL NOT NULL DEFAULT 8,
            photo_path TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            sync_state TEXT NOT NULL DEFAULT 'pending'
          )
        ''');
        await db.execute(
          'CREATE INDEX IF NOT EXISTS idx_explorer_nodes_field '
          'ON explorer_nodes(field_id)',
        );
        await db.execute('''
          CREATE TABLE IF NOT EXISTS explorer_meta (
            key TEXT PRIMARY KEY,
            value TEXT
          )
        ''');
      },
    );
    _db = db;
    return db;
  }

  Future<void> initialise() async {
    await _database();
    await importBundledKmlIfNeeded();
  }

  /// Imports `assets/Crop.kml` once (and again if the bundled file changes).
  ///
  /// Re-import only refreshes geometry. Farmer-renamed fields and all notes
  /// are preserved.
  Future<KmlImportResult?> importBundledKmlIfNeeded({bool force = false}) async {
    if (!force) {
      final meta = await _getMeta('bundled_kml_fingerprint');
      if (meta != null && meta == await _bundledFingerprint()) return null;
    }
    final raw = await rootBundle.loadString(bundledKmlAsset);
    final result = _kmlService.parse(raw, sourceName: 'Crop.kml');
    await _persistImport(result);
    await _setMeta('bundled_kml_fingerprint', await _bundledFingerprint());
    return result;
  }

  Future<String> _bundledFingerprint() async {
    final data = await rootBundle.load(bundledKmlAsset);
    return '${data.lengthInBytes}_${data.lengthInBytes * 31}';
  }

  Future<KmlImportResult> importKmlText(
    String text, {
    String? sourceName,
  }) async {
    final result = _kmlService.parse(text, sourceName: sourceName);
    if (!result.hasGeometry) {
      throw const KmlParseException(
        'No field boundary polygon was found in this KML file.',
      );
    }
    await _persistImport(result);
    return result;
  }

  Future<void> _persistImport(KmlImportResult result) async {
    final db = await _database();
    for (final field in result.fields) {
      final existing = await db.query(
        'explorer_fields',
        where: 'id = ?',
        whereArgs: [field.id],
        limit: 1,
      );
      if (existing.isEmpty) {
        await _insertField(db, field);
      } else {
        await db.update(
          'explorer_fields',
          {
            'area_m2': field.areaM2,
            'boundary_json': jsonEncode(field.boundary.map((e) => e.toJson()).toList()),
            'corners_json': jsonEncode(field.corners.map((e) => e.toJson()).toList()),
            'source_name': field.sourceName,
            'updated_at': DateTime.now().toIso8601String(),
            'sync_state': 'pending',
          },
          where: 'id = ?',
          whereArgs: [field.id],
        );
      }
    }
    for (final node in result.looseMarkers) {
      final existing = await db.query(
        'explorer_nodes',
        where: 'id = ?',
        whereArgs: [node.id],
        limit: 1,
      );
      if (existing.isEmpty) {
        await db.insert(
          'explorer_nodes',
          _nodeRow(node),
          conflictAlgorithm: ConflictAlgorithm.ignore,
        );
      }
    }
  }

  Future<List<ExplorerField>> getFields() async {
    final db = await _database();
    final rows = await db.query('explorer_fields', orderBy: 'updated_at DESC');
    return rows.map(_fieldFromRow).toList();
  }

  Future<ExplorerField?> getField(String id) async {
    final db = await _database();
    final rows =
        await db.query('explorer_fields', where: 'id = ?', whereArgs: [id], limit: 1);
    if (rows.isEmpty) return null;
    return _fieldFromRow(rows.first);
  }

  Future<List<ExplorerNode>> getNodes(String fieldId) async {
    final db = await _database();
    final rows = await db.query(
      'explorer_nodes',
      where: 'field_id = ?',
      whereArgs: [fieldId],
      orderBy: 'updated_at DESC',
    );
    return rows.map(_nodeFromRow).toList();
  }

  Future<Map<String, int>> nodeCounts(String fieldId) async {
    final db = await _database();
    final rows = await db.rawQuery(
      'SELECT category, COUNT(*) AS total FROM explorer_nodes '
      'WHERE field_id = ? GROUP BY category',
      [fieldId],
    );
    return {
      for (final row in rows)
        '${row['category']}': (row['total'] as num).toInt(),
    };
  }

  Future<void> saveField(ExplorerField field) async {
    final db = await _database();
    final existing = await db.query(
      'explorer_fields',
      where: 'id = ?',
      whereArgs: [field.id],
      limit: 1,
    );
    if (existing.isEmpty) {
      await _insertField(db, field);
    } else {
      await db.update(
        'explorer_fields',
        _fieldRow(field)..remove('created_at'),
        where: 'id = ?',
        whereArgs: [field.id],
      );
    }
  }

  Future<void> saveNode(ExplorerNode node) async {
    final db = await _database();
    await db.insert(
      'explorer_nodes',
      _nodeRow(node),
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<void> deleteNode(String id) async {
    final db = await _database();
    await db.delete('explorer_nodes', where: 'id = ?', whereArgs: [id]);
    await _setMeta('deleted_node_${id}', DateTime.now().toIso8601String());
  }

  Future<void> deleteField(String id) async {
    final db = await _database();
    await db.delete('explorer_nodes', where: 'field_id = ?', whereArgs: [id]);
    await db.delete('explorer_fields', where: 'id = ?', whereArgs: [id]);
    await _setMeta('deleted_field_$id', DateTime.now().toIso8601String());
  }

  Future<List<ExplorerField>> pendingFields() async {
    final db = await _database();
    final rows = await db.query(
      'explorer_fields',
      where: 'sync_state != ?',
      whereArgs: ['synced'],
    );
    return rows.map(_fieldFromRow).toList();
  }

  Future<List<ExplorerNode>> pendingNodes() async {
    final db = await _database();
    final rows = await db.query(
      'explorer_nodes',
      where: 'sync_state != ?',
      whereArgs: ['synced'],
    );
    return rows.map(_nodeFromRow).toList();
  }

  Future<List<String>> pendingDeletions() async {
    final db = await _database();
    final rows = await db.query(
      'explorer_meta',
      where: "key LIKE 'deleted_%'",
    );
    return rows.map((r) => '${r['key']}').toList();
  }

  Future<void> markFieldsSynced() async {
    final db = await _database();
    await db.update(
      'explorer_fields',
      {'sync_state': 'synced'},
      where: 'sync_state != ?',
      whereArgs: ['synced'],
    );
  }

  Future<void> markNodesSynced() async {
    final db = await _database();
    await db.update(
      'explorer_nodes',
      {'sync_state': 'synced'},
      where: 'sync_state != ?',
      whereArgs: ['synced'],
    );
  }

  Future<void> clearDeletedMarkers(List<String> keys) async {
    final db = await _database();
    for (final key in keys) {
      await db.delete('explorer_meta', where: 'key = ?', whereArgs: [key]);
    }
  }

  Future<DateTime?> lastSyncedAt() async {
    final raw = await _getMeta('last_sync_at');
    return raw == null ? null : DateTime.tryParse(raw);
  }

  Future<void> setLastSyncedAt(DateTime value) =>
      _setMeta('last_sync_at', value.toIso8601String());

  Future<String?> _getMeta(String key) async {
    final db = await _database();
    final rows =
        await db.query('explorer_meta', where: 'key = ?', whereArgs: [key], limit: 1);
    if (rows.isEmpty) return null;
    return rows.first['value'] as String?;
  }

  Future<void> _setMeta(String key, String value) async {
    final db = await _database();
    await db.insert(
      'explorer_meta',
      {'key': key, 'value': value},
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<void> _insertField(Database db, ExplorerField field) async {
    await db.insert(
      'explorer_fields',
      _fieldRow(field),
      conflictAlgorithm: ConflictAlgorithm.ignore,
    );
  }

  Map<String, Object?> _fieldRow(ExplorerField field) => {
        'id': field.id,
        'name': field.name,
        'crop_name': field.cropName,
        'area_m2': field.areaM2,
        'boundary_json':
            jsonEncode(field.boundary.map((e) => e.toJson()).toList()),
        'corners_json':
            jsonEncode(field.corners.map((e) => e.toJson()).toList()),
        'source_name': field.sourceName,
        'created_at': field.createdAt.toIso8601String(),
        'updated_at': field.updatedAt.toIso8601String(),
        'sync_state': field.syncState,
      };

  Map<String, Object?> _nodeRow(ExplorerNode node) => {
        'id': node.id,
        'field_id': node.fieldId,
        'name': node.name,
        'category': node.category.name,
        'description': node.description,
        'lat': node.position.lat,
        'lng': node.position.lng,
        'radius_m': node.radiusM,
        'photo_path': node.photoPath,
        'created_at': node.createdAt.toIso8601String(),
        'updated_at': node.updatedAt.toIso8601String(),
        'sync_state': node.syncState,
      };

  ExplorerField _fieldFromRow(Map<String, Object?> row) {
    final boundary = (jsonDecode('${row['boundary_json']}') as List)
        .map((e) => ExplorerLatLng.fromJson(Map<String, dynamic>.from(e as Map)))
        .toList();
    final corners = (jsonDecode('${row['corners_json']}') as List)
        .map((e) => FieldCorner.fromJson(Map<String, dynamic>.from(e as Map)))
        .toList();
    return ExplorerField(
      id: '${row['id']}',
      name: '${row['name']}',
      cropName: row['crop_name'] as String?,
      areaM2: (row['area_m2'] as num?)?.toDouble() ?? 0,
      boundary: boundary,
      corners: corners,
      sourceName: row['source_name'] as String?,
      createdAt:
          DateTime.tryParse('${row['created_at']}') ?? DateTime.now(),
      updatedAt:
          DateTime.tryParse('${row['updated_at']}') ?? DateTime.now(),
      syncState: '${row['sync_state'] ?? 'pending'}',
    );
  }

  ExplorerNode _nodeFromRow(Map<String, Object?> row) => ExplorerNode(
        id: '${row['id']}',
        fieldId: '${row['field_id']}',
        name: '${row['name']}',
        category: NodeCategoryX.fromKey(row['category'] as String?),
        description: row['description'] as String?,
        position: ExplorerLatLng(
          (row['lat'] as num).toDouble(),
          (row['lng'] as num).toDouble(),
        ),
        radiusM: (row['radius_m'] as num?)?.toDouble() ?? 8,
        photoPath: row['photo_path'] as String?,
        createdAt:
            DateTime.tryParse('${row['created_at']}') ?? DateTime.now(),
        updatedAt:
            DateTime.tryParse('${row['updated_at']}') ?? DateTime.now(),
        syncState: '${row['sync_state'] ?? 'pending'}',
      );
}
