import 'package:flutter/material.dart';

import '../services/app_shell_controller.dart';

/// Wraps a section and briefly highlights it when the voice assistant navigates
/// to it.
class AiHighlightAnchor extends StatefulWidget {
  final String targetKey;
  final Widget child;
  final EdgeInsetsGeometry margin;

  const AiHighlightAnchor({
    super.key,
    required this.targetKey,
    required this.child,
    this.margin = EdgeInsets.zero,
  });

  @override
  State<AiHighlightAnchor> createState() => _AiHighlightAnchorState();
}

class _AiHighlightAnchorState extends State<AiHighlightAnchor> {
  bool _highlight = false;
  int _lastPulse = -1;

  @override
  void initState() {
    super.initState();
    AppShellController.highlightPulse.addListener(_onPulse);
    WidgetsBinding.instance.addPostFrameCallback((_) => _onPulse());
  }

  @override
  void dispose() {
    AppShellController.highlightPulse.removeListener(_onPulse);
    super.dispose();
  }

  void _onPulse() {
    if (!mounted) return;
    final pulse = AppShellController.highlightPulse.value;
    if (pulse == _lastPulse) return;
    if (AppShellController.highlightTarget.value != widget.targetKey) return;
    _lastPulse = pulse;
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (!mounted) return;
      try {
        await Scrollable.ensureVisible(
          context,
          duration: const Duration(milliseconds: 420),
          curve: Curves.easeOutCubic,
          alignment: 0.12,
        );
      } catch (_) {}
      if (!mounted) return;
      setState(() => _highlight = true);
      await Future<void>.delayed(const Duration(milliseconds: 1800));
      if (!mounted) return;
      setState(() => _highlight = false);
      if (AppShellController.highlightTarget.value == widget.targetKey) {
        AppShellController.clearHighlight();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedContainer(
      duration: const Duration(milliseconds: 280),
      margin: widget.margin,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: _highlight ? const Color(0xFF60A5FA) : Colors.transparent,
          width: 2,
        ),
        boxShadow: _highlight
            ? [
                BoxShadow(
                  color: const Color(0xFF3B82F6).withValues(alpha: 0.25),
                  blurRadius: 18,
                  spreadRadius: 1,
                ),
              ]
            : const [],
      ),
      child: widget.child,
    );
  }
}
