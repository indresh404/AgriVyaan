import 'package:flutter/material.dart';

import '../services/agent_controller.dart';
import '../utils/app_theme.dart';

/// Voice AI tab. Uses [AgentController] shared with the floating overlay.
class AgentScreen extends StatefulWidget {
  final AgentController controller;

  const AgentScreen({super.key, required this.controller});

  @override
  State<AgentScreen> createState() => _AgentScreenState();
}

class _AgentScreenState extends State<AgentScreen> {
  final _inputCtrl = TextEditingController();
  final _scrollCtrl = ScrollController();
  int _lastCount = 0;
  String? _lastPartial;

  @override
  void initState() {
    super.initState();
    widget.controller.seedWelcomeIfEmpty();
    widget.controller.addListener(_onControllerChanged);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onControllerChanged);
    _inputCtrl.dispose();
    _scrollCtrl.dispose();
    super.dispose();
  }

  void _onControllerChanged() {
    final count = widget.controller.messages.length;
    final partial = widget.controller.partialTranscript;
    if (count != _lastCount || partial != _lastPartial) {
      _lastCount = count;
      _lastPartial = partial;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted || !_scrollCtrl.hasClients) return;
        _scrollCtrl.animateTo(
          _scrollCtrl.position.maxScrollExtent,
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOut,
        );
      });
    }
  }

  Future<void> _send() async {
    final text = _inputCtrl.text.trim();
    if (text.isEmpty) return;
    _inputCtrl.clear();
    await widget.controller.sendText(text);
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    return Scaffold(
      backgroundColor: AppTheme.scaffoldBackground,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: AppTheme.textPrimary,
        title: const Row(
          children: [
            Icon(Icons.auto_awesome, color: AppTheme.primaryBlue, size: 20),
            SizedBox(width: 8),
            Text('Voice AI', style: TextStyle(fontWeight: FontWeight.w700)),
          ],
        ),
        actions: [
          IconButton(
            tooltip: c.ttsEnabled ? 'Turn voice replies off' : 'Turn voice replies on',
            onPressed: c.toggleTts,
            icon: Icon(
              c.ttsEnabled ? Icons.volume_up_rounded : Icons.volume_off_rounded,
              color: AppTheme.primaryBlue,
            ),
          ),
          IconButton(
            tooltip: 'New conversation',
            onPressed: c.isSending ? null : c.resetConversation,
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      body: SafeArea(
        bottom: false,
        child: Column(
          children: [
            Expanded(
              child: ListenableBuilder(
                listenable: c,
                builder: (context, _) {
                  return ListView.builder(
                    controller: _scrollCtrl,
                    padding: const EdgeInsets.fromLTRB(14, 14, 14, 16),
                    itemCount: c.messages.length,
                    itemBuilder: (context, index) {
                      return _bubble(c.messages[index]);
                    },
                  );
                },
              ),
            ),
            ListenableBuilder(
              listenable: c,
              builder: (context, _) {
                final children = <Widget>[];
                if (c.statusNote != null) {
                  children.add(
                    Padding(
                      padding: const EdgeInsets.fromLTRB(14, 0, 14, 6),
                      child: Row(
                        children: [
                          const Icon(Icons.info_outline, size: 15, color: AppTheme.textSecondary),
                          const SizedBox(width: 6),
                          Expanded(
                            child: Text(
                              c.statusNote!,
                              style: const TextStyle(fontSize: 12, color: AppTheme.textSecondary),
                            ),
                          ),
                        ],
                      ),
                    ),
                  );
                }
                if (c.error != null) {
                  children.add(
                    Container(
                      width: double.infinity,
                      margin: const EdgeInsets.fromLTRB(14, 0, 14, 8),
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: Colors.red.shade50,
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Text(
                        c.error!,
                        style: TextStyle(color: Colors.red.shade800, fontSize: 12.5),
                      ),
                    ),
                  );
                }
                if (c.pendingConfirmation != null) {
                  final summary = (c.pendingConfirmation!['summary'] ?? 'Save this item?').toString();
                  children.add(
                    Container(
                      margin: const EdgeInsets.fromLTRB(14, 0, 14, 8),
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: AppTheme.primaryBlue.withValues(alpha: 0.35)),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            summary,
                            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                          ),
                          const SizedBox(height: 10),
                          Row(
                            children: [
                              Expanded(
                                child: OutlinedButton(
                                  onPressed: c.isSending ? null : c.cancelPending,
                                  child: const Text('Cancel'),
                                ),
                              ),
                              const SizedBox(width: 10),
                              Expanded(
                                child: FilledButton.icon(
                                  onPressed: c.isSending ? null : c.confirmPending,
                                  icon: const Icon(Icons.check, size: 18),
                                  label: const Text('Confirm & Save'),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  );
                }
                if (c.isListening) {
                  children.add(
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 0, 16, 6),
                      child: Row(
                        children: [
                          const Icon(Icons.mic, size: 16, color: Colors.red),
                          const SizedBox(width: 6),
                          Expanded(
                            child: Text(
                              c.partialTranscript.isEmpty
                                  ? 'Listening...'
                                  : c.partialTranscript,
                              style: const TextStyle(fontSize: 12.5, color: AppTheme.textSecondary),
                            ),
                          ),
                        ],
                      ),
                    ),
                  );
                }
                return Column(mainAxisSize: MainAxisSize.min, children: children);
              },
            ),
            Container(
              padding: EdgeInsets.fromLTRB(12, 8, 12, 12 + MediaQuery.of(context).padding.bottom),
              decoration: const BoxDecoration(
                color: Colors.white,
                border: Border(top: BorderSide(color: AppTheme.border)),
              ),
              child: ListenableBuilder(
                listenable: c,
                builder: (context, _) {
                  return Row(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      IconButton.filled(
                        tooltip: c.isListening ? 'Stop listening' : 'Speak',
                        onPressed: c.isSending ? null : c.toggleListening,
                        style: IconButton.styleFrom(
                          backgroundColor: c.isListening ? Colors.red : AppTheme.primaryBlue,
                          foregroundColor: Colors.white,
                        ),
                        icon: Icon(c.isListening ? Icons.stop_rounded : Icons.mic_none_rounded),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: TextField(
                          controller: _inputCtrl,
                          enabled: !c.isSending,
                          minLines: 1,
                          maxLines: 4,
                          textInputAction: TextInputAction.send,
                          onSubmitted: (_) => _send(),
                          decoration: InputDecoration(
                            hintText: c.inputHint,
                            filled: true,
                            fillColor: AppTheme.scaffoldBackground,
                            contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                            border: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(22),
                              borderSide: BorderSide.none,
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      IconButton.filled(
                        tooltip: 'Send',
                        onPressed: c.isSending ? null : _send,
                        style: IconButton.styleFrom(
                          backgroundColor: AppTheme.primaryBlue,
                          foregroundColor: Colors.white,
                        ),
                        icon: c.isSending
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Icon(Icons.send_rounded),
                      ),
                    ],
                  );
                },
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _bubble(AgentMessage m) {
    final isUser = m.role == 'user';
    final isError = m.role == 'error';
    final bg = isUser
        ? AppTheme.primaryBlue
        : isError
            ? Colors.red.shade50
            : Colors.white;
    final fg = isUser
        ? Colors.white
        : isError
            ? Colors.red.shade900
            : AppTheme.textPrimary;
    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.82),
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(16),
            topRight: const Radius.circular(16),
            bottomLeft: Radius.circular(isUser ? 16 : 4),
            bottomRight: Radius.circular(isUser ? 4 : 16),
          ),
          border: isUser ? null : Border.all(color: AppTheme.border),
        ),
        child: Text(
          m.text,
          style: TextStyle(color: fg, fontSize: 14, height: 1.35),
        ),
      ),
    );
  }
}
