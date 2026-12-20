import 'package:flutter/material.dart';

import '../models/backend_models.dart';
import '../services/api_service.dart';
import '../services/app_state.dart';
import '../utils/app_theme.dart';
import 'crop_form_screen.dart';

/// Lists crops saved on the backend for one field and supports add / edit /
/// mark harvested / delete.
class FieldCropsScreen extends StatefulWidget {
  final String fieldId;
  final String fieldName;

  const FieldCropsScreen({
    super.key,
    required this.fieldId,
    required this.fieldName,
  });

  @override
  State<FieldCropsScreen> createState() => _FieldCropsScreenState();
}

class _FieldCropsScreenState extends State<FieldCropsScreen> {
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final app = AppStateProvider.maybeOf(context);
      if (app != null) app.refreshCrops();
    });
  }

  Future<void> _openForm([CropModel? crop]) async {
    await Navigator.push<bool>(
      context,
      MaterialPageRoute(
        builder: (_) => CropFormScreen(
          fieldId: widget.fieldId,
          existingCrop: crop,
        ),
      ),
    );
  }

  Future<void> _markHarvested(CropModel crop) async {
    final app = AppStateProvider.of(context);
    setState(() => _busy = true);
    try {
      await app.updateCrop(crop.id, {
        'status': 'harvested',
        'growth_stage': 'Harvested',
      });
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Crop marked as harvested.')),
        );
      }
    } catch (e) {
      final msg = e is ApiException ? e.message : e.toString();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not update crop: $msg')),
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _deleteCrop(CropModel crop) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete crop?'),
        content: Text('Remove "${crop.cropName}" from this field?'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, true),
            style: FilledButton.styleFrom(backgroundColor: AppTheme.error),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    final app = AppStateProvider.of(context);
    setState(() => _busy = true);
    try {
      await app.deleteCrop(crop.id);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Crop deleted.')),
        );
      }
    } catch (e) {
      final msg = e is ApiException ? e.message : e.toString();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not delete crop: $msg')),
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Color _priorityColor(String status) {
    switch (status.toLowerCase()) {
      case 'harvested':
        return Colors.green.shade700;
      case 'failed':
        return Colors.red.shade700;
      case 'archived':
        return Colors.grey.shade700;
      default:
        return AppTheme.primaryBlue;
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppStateProvider.of(context);
    final crops = app.cropsForField(widget.fieldId);
    final loading = app.isLoadingCrops && crops.isEmpty;
    final error = app.cropsError;

    return Scaffold(
      backgroundColor: AppTheme.scaffoldBackground,
      appBar: AppBar(
        title: Text('Crops · ${widget.fieldName}'),
        backgroundColor: Colors.white,
        foregroundColor: AppTheme.textPrimary,
        actions: [
          IconButton(
            tooltip: 'Refresh',
            onPressed: () => app.refreshCrops(),
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _busy ? null : () => _openForm(),
        icon: const Icon(Icons.add),
        label: const Text('Add Crop'),
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () => app.refreshCrops(),
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 90),
            children: [
              if (loading)
                const Padding(
                  padding: EdgeInsets.only(top: 80),
                  child: Center(child: CircularProgressIndicator()),
                )
              else if (error != null && crops.isEmpty)
                _buildError(error, () => app.refreshCrops())
              else if (crops.isEmpty)
                _buildEmpty()
              else ...[
                if (error != null)
                  Container(
                    margin: const EdgeInsets.only(bottom: 10),
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: Colors.orange.shade50,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Text('Showing saved crops. Refresh failed: $error'),
                  ),
                ...crops.map(_buildCropCard),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildError(String message, VoidCallback onRetry) {
    return Padding(
      padding: const EdgeInsets.only(top: 60),
      child: Column(
        children: [
          const Icon(Icons.cloud_off_rounded, size: 54, color: AppTheme.textLight),
          const SizedBox(height: 12),
          const Text(
            'Could not load crops',
            style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
          ),
          const SizedBox(height: 6),
          Text(message, textAlign: TextAlign.center, style: const TextStyle(color: AppTheme.textSecondary)),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: onRetry,
            icon: const Icon(Icons.refresh),
            label: const Text('Retry'),
          ),
        ],
      ),
    );
  }

  Widget _buildEmpty() {
    return Padding(
      padding: const EdgeInsets.only(top: 60),
      child: Column(
        children: [
          const Icon(Icons.eco_outlined, size: 54, color: AppTheme.textLight),
          const SizedBox(height: 12),
          const Text(
            'No crops saved for this field yet',
            style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
          ),
          const SizedBox(height: 6),
          const Text(
            'Tap Add Crop or ask the Voice AI assistant to add a crop.',
            textAlign: TextAlign.center,
            style: TextStyle(color: AppTheme.textSecondary),
          ),
          const SizedBox(height: 14),
          ElevatedButton.icon(
            onPressed: () => _openForm(),
            icon: const Icon(Icons.add),
            label: const Text('Add Crop'),
          ),
        ],
      ),
    );
  }

  Widget _buildCropCard(CropModel crop) {
    final color = _priorityColor(crop.status);
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(14, 12, 6, 12),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            CircleAvatar(
              backgroundColor: color.withValues(alpha: 0.12),
              child: Icon(Icons.grass, color: color),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    crop.cropName,
                    style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                  ),
                  if (crop.variety != null && crop.variety!.isNotEmpty)
                    Text('Variety: ${crop.variety}', style: const TextStyle(fontSize: 13)),
                  const SizedBox(height: 4),
                  Wrap(
                    spacing: 8,
                    runSpacing: 4,
                    children: [
                      _chip('Stage: ${crop.growthStage}', AppTheme.primaryBlue),
                      _chip(crop.status.toUpperCase(), color),
                    ],
                  ),
                  if (crop.sowingDate != null)
                    Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: Text('Sown: ${crop.sowingDate}', style: const TextStyle(fontSize: 12, color: AppTheme.textSecondary)),
                    ),
                  if (crop.expectedHarvestDate != null)
                    Text('Expected harvest: ${crop.expectedHarvestDate}', style: const TextStyle(fontSize: 12, color: AppTheme.textSecondary)),
                  if (crop.notes != null && crop.notes!.isNotEmpty)
                    Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: Text(crop.notes!, style: const TextStyle(fontSize: 12)),
                    ),
                ],
              ),
            ),
            PopupMenuButton<String>(
              enabled: !_busy,
              onSelected: (value) {
                if (value == 'edit') _openForm(crop);
                if (value == 'harvest') _markHarvested(crop);
                if (value == 'delete') _deleteCrop(crop);
              },
              itemBuilder: (_) => [
                const PopupMenuItem(value: 'edit', child: Text('Edit crop')),
                if (crop.status != 'harvested')
                  const PopupMenuItem(value: 'harvest', child: Text('Mark harvested')),
                const PopupMenuItem(value: 'delete', child: Text('Delete crop')),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _chip(String label, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.1),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        label,
        style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: color),
      ),
    );
  }
}
