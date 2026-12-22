import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:uuid/uuid.dart';

import '../models/field_explorer_models.dart';
import '../utils/app_theme.dart';

/// Create or edit a field observation. Works offline; photos are copied into
/// app-private storage so they survive the picker's temporary file cleanup.
class FieldNodeEditorScreen extends StatefulWidget {
  final ExplorerField field;
  final ExplorerNode? node;
  final ExplorerLatLng initialLocation;
  final NodeCategory initialCategory;

  const FieldNodeEditorScreen({
    super.key,
    required this.field,
    this.node,
    required this.initialLocation,
    this.initialCategory = NodeCategory.suspicious,
  });

  @override
  State<FieldNodeEditorScreen> createState() => _FieldNodeEditorScreenState();
}

class _FieldNodeEditorScreenState extends State<FieldNodeEditorScreen> {
  late final TextEditingController _nameController;
  late final TextEditingController _noteController;
  late NodeCategory _category;
  late double _radius;
  late ExplorerLatLng _location;
  String? _photoPath;
  bool _locating = false;
  bool _saving = false;
  String? _error;

  bool get _isEditing => widget.node != null;

  @override
  void initState() {
    super.initState();
    final node = widget.node;
    _category = node?.category ?? widget.initialCategory;
    _radius = node?.radiusM ?? 10;
    _location = node?.position ?? widget.initialLocation;
    _photoPath = node?.photoPath;
    _nameController = TextEditingController(
      text: node?.name ?? _category.label,
    );
    _noteController = TextEditingController(text: node?.description ?? '');
  }

  @override
  void dispose() {
    _nameController.dispose();
    _noteController.dispose();
    super.dispose();
  }

  Future<void> _useMyLocation() async {
    setState(() {
      _locating = true;
      _error = null;
    });
    try {
      final permission = await Geolocator.checkPermission();
      var effective = permission;
      if (permission == LocationPermission.denied) {
        effective = await Geolocator.requestPermission();
      }
      if (effective == LocationPermission.denied ||
          effective == LocationPermission.deniedForever) {
        if (mounted) {
          setState(() => _error =
              'Location permission is off. You can still place the point by tapping the map.');
        }
        return;
      }
      final position = await Geolocator.getCurrentPosition(
        desiredAccuracy: LocationAccuracy.high,
        timeLimit: const Duration(seconds: 20),
      );
      if (!mounted) return;
      setState(() => _location =
          ExplorerLatLng(position.latitude, position.longitude));
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Could not get a GPS fix. Move to open sky and retry.');
      }
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  Future<void> _pickPhoto() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.image,
        allowMultiple: false,
      );
      if (result == null || result.files.isEmpty) return;
      final path = result.files.single.path;
      if (path == null) return;
      final support = await getApplicationSupportDirectory();
      final directory = Directory(p.join(support.path, 'explorer_photos'));
      await directory.create(recursive: true);
      final extension = p.extension(path).isEmpty ? '.jpg' : p.extension(path);
      final target = p.join(directory.path, '${const Uuid().v4()}$extension');
      await File(path).copy(target);
      if (mounted) setState(() => _photoPath = target);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Could not add that photo.');
      }
    }
  }

  Future<void> _save() async {
    final name = _nameController.text.trim();
    if (name.isEmpty) {
      setState(() => _error = 'Give this note a short name.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    final now = DateTime.now();
    final node = ExplorerNode(
      id: widget.node?.id ?? const Uuid().v4(),
      fieldId: widget.field.id,
      name: name,
      category: _category,
      description: _noteController.text.trim().isEmpty
          ? null
          : _noteController.text.trim(),
      position: _location,
      radiusM: _category.isArea ? _radius : 4,
      photoPath: _photoPath,
      createdAt: widget.node?.createdAt ?? now,
      updatedAt: now,
      syncState: 'pending',
    );
    if (mounted) Navigator.pop(context, node);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.grey.shade50,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF12325B),
        elevation: 0,
        title: Text(
          _isEditing ? 'Edit field note' : 'Add field note',
          style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 17),
        ),
        actions: [
          if (_isEditing)
            IconButton(
              tooltip: 'Delete note',
              onPressed: () async {
                Navigator.pop(context, 'delete');
              },
              icon: const Icon(Icons.delete_outline_rounded),
            ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 120),
        children: [
          _sectionTitle('What did you see?'),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: NodeCategory.values.map((category) {
              final selected = category == _category;
              return ChoiceChip(
                selected: selected,
                onSelected: (_) {
                  setState(() {
                    final wasDefault = NodeCategory.values
                        .any((c) => c.label == _nameController.text.trim());
                    _category = category;
                    if (wasDefault || _nameController.text.trim().isEmpty) {
                      _nameController.text = category.label;
                    }
                  });
                },
                avatar: Icon(category.icon, size: 18, color: category.color),
                label: Text(category.shortLabel),
                selectedColor: category.color.withValues(alpha: 0.18),
                side: BorderSide(
                  color: selected ? category.color : Colors.grey.shade300,
                ),
              );
            }).toList(),
          ),
          const SizedBox(height: 8),
          _helper(
            _category == NodeCategory.water
                ? 'Blue area shows water, logging or a wet patch.'
                : _category == NodeCategory.suspicious
                    ? 'Pink area marks a spot to check again.'
                    : 'Area overlays are for your own notes, not a diagnosis.',
          ),
          const SizedBox(height: 18),
          _sectionTitle('Short name'),
          TextField(
            controller: _nameController,
            textCapitalization: TextCapitalization.sentences,
            decoration: _inputDecoration('Example: Yellow leaves near pump'),
          ),
          const SizedBox(height: 14),
          _sectionTitle('Note (optional)'),
          TextField(
            controller: _noteController,
            minLines: 2,
            maxLines: 4,
            textCapitalization: TextCapitalization.sentences,
            decoration: _inputDecoration(
              'What you saw, when you saw it, or what you plan to check',
            ),
          ),
          const SizedBox(height: 18),
          _sectionTitle('Location'),
          Card(
            elevation: 0,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(14),
              side: BorderSide(color: Colors.grey.shade200),
            ),
            child: ListTile(
              leading: const Icon(Icons.my_location_rounded,
                  color: AppTheme.primaryBlue),
              title: Text(
                '${_location.lat.toStringAsFixed(6)}, ${_location.lng.toStringAsFixed(6)}',
                style: const TextStyle(fontWeight: FontWeight.w600),
              ),
              subtitle: const Text('Tap the map to change, or use GPS'),
              trailing: _locating
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : TextButton(
                      onPressed: _useMyLocation,
                      child: const Text('My GPS'),
                    ),
            ),
          ),
          if (_category.isArea) ...[
            const SizedBox(height: 18),
            _sectionTitle('Highlight size: ${_radius.round()} m radius'),
            Slider(
              value: _radius,
              min: 3,
              max: 60,
              divisions: 19,
              label: '${_radius.round()} m',
              activeColor: _category.color,
              onChanged: (value) => setState(() => _radius = value),
            ),
            _helper(
              'The coloured circle is an approximate area. It is not a measured '
              'or verified crop zone.',
            ),
          ],
          const SizedBox(height: 18),
          _sectionTitle('Photo (optional)'),
          if (_photoPath != null)
            Stack(
              children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(14),
                  child: Image.file(
                    File(_photoPath!),
                    height: 180,
                    width: double.infinity,
                    fit: BoxFit.cover,
                    errorBuilder: (_, __, ___) => Container(
                      height: 100,
                      color: Colors.grey.shade200,
                      alignment: Alignment.center,
                      child: const Text('Photo file not found'),
                    ),
                  ),
                ),
                Positioned(
                  right: 8,
                  top: 8,
                  child: IconButton.filledTonal(
                    onPressed: () => setState(() => _photoPath = null),
                    icon: const Icon(Icons.close_rounded),
                  ),
                ),
              ],
            ),
          if (_photoPath == null)
            OutlinedButton.icon(
              onPressed: _pickPhoto,
              icon: const Icon(Icons.add_a_photo_outlined),
              label: const Text('Add a photo'),
            ),
          if (_error != null) ...[
            const SizedBox(height: 14),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(Icons.info_outline_rounded,
                    size: 18, color: Color(0xFFB3261E)),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    _error!,
                    style: const TextStyle(color: Color(0xFFB3261E), fontSize: 12),
                  ),
                ),
              ],
            ),
          ],
        ],
      ),
      bottomSheet: Container(
        color: Colors.white,
        padding: EdgeInsets.fromLTRB(
          16,
          12,
          16,
          12 + MediaQuery.of(context).padding.bottom,
        ),
        child: FilledButton.icon(
          onPressed: _saving ? null : _save,
          icon: const Icon(Icons.save_outlined),
          label: Text(_isEditing ? 'Save changes' : 'Save note'),
          style: FilledButton.styleFrom(
            minimumSize: const Size.fromHeight(50),
            backgroundColor: AppTheme.primaryBlue,
          ),
        ),
      ),
    );
  }

  Widget _sectionTitle(String text) => Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Text(
          text,
          style: const TextStyle(
            fontSize: 13,
            fontWeight: FontWeight.w800,
            color: Color(0xFF12325B),
          ),
        ),
      );

  Widget _helper(String text) => Padding(
        padding: const EdgeInsets.only(top: 6),
        child: Text(
          text,
          style: TextStyle(fontSize: 11, color: Colors.blueGrey.shade600),
        ),
      );

  InputDecoration _inputDecoration(String hint) => InputDecoration(
        hintText: hint,
        filled: true,
        fillColor: Colors.white,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: Colors.grey.shade200),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: Colors.grey.shade200),
        ),
      );
}
