import '../core/config/app_config.dart';
import '../models/field_explorer_models.dart';
import 'api_service.dart';
import 'explorer_storage_service.dart';

/// Result of a background sync attempt.
class ExplorerSyncResult {
  final bool attempted;
  final bool success;
  final String? message;
  final int fields;
  final int nodes;

  const ExplorerSyncResult({
    required this.attempted,
    required this.success,
    this.message,
    this.fields = 0,
    this.nodes = 0,
  });

  static const idle = ExplorerSyncResult(attempted: false, success: false);
}

/// Pushes locally created fields/notes to the backend (which owns Supabase).
///
/// The map never waits for this call: everything is written to SQLite first.
/// A failed push is retried on the next screen open or manual "Sync now".
class ExplorerSyncService {
  ExplorerSyncService(this._storage);

  final ExplorerStorageService _storage;
  DateTime? _lastAttempt;

  Future<ExplorerSyncResult> sync({bool force = false}) async {
    if (!AppConfig.hasValidBackendUrl) {
      return const ExplorerSyncResult(
        attempted: false,
        success: false,
        message: 'Backend is not configured.',
      );
    }
    final now = DateTime.now();
    if (!force &&
        _lastAttempt != null &&
        now.difference(_lastAttempt!) < const Duration(seconds: 45)) {
      return ExplorerSyncResult.idle;
    }
    _lastAttempt = now;

    final fields = await _storage.pendingFields();
    final nodes = await _storage.pendingNodes();
    final deletions = await _storage.pendingDeletions();

    if (fields.isEmpty && nodes.isEmpty && deletions.isEmpty) {
      return ExplorerSyncResult(
        attempted: true,
        success: true,
        message: 'Everything is already synced.',
      );
    }

    final deletedNodeIds = <String>[];
    final deletedFieldIds = <String>[];
    for (final key in deletions) {
      if (key.startsWith('deleted_node_')) {
        deletedNodeIds.add(key.substring('deleted_node_'.length));
      } else if (key.startsWith('deleted_field_')) {
        deletedFieldIds.add(key.substring('deleted_field_'.length));
      }
    }

    try {
      await ApiService.post('/explorer/sync', {
        'fields': fields.map<Map<String, dynamic>>((f) => f.toSyncJson()).toList(),
        'nodes': nodes.map<Map<String, dynamic>>((n) => n.toSyncJson()).toList(),
        'deleted_node_ids': deletedNodeIds,
        'deleted_field_ids': deletedFieldIds,
      });
      await _storage.markFieldsSynced();
      await _storage.markNodesSynced();
      await _storage.clearDeletedMarkers(deletions);
      await _storage.setLastSyncedAt(now);
      return ExplorerSyncResult(
        attempted: true,
        success: true,
        message: 'Synced ${fields.length} field(s) and ${nodes.length} note(s).',
        fields: fields.length,
        nodes: nodes.length,
      );
    } catch (_) {
      return ExplorerSyncResult(
        attempted: true,
        success: false,
        message: 'Saved on this phone. It will sync when you are online.',
      );
    }
  }

  Future<List<ExplorerField>> pendingFields() => _storage.pendingFields();
}
