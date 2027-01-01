import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/material.dart';
import 'package:speech_to_text/speech_to_text.dart' as stt;

import '../models/field_inquiry.dart';
import '../services/api_service.dart';
import '../services/app_state.dart';

class InquiryVoiceAssistantSheet extends StatefulWidget {
  final InquiryDetail detail;

  const InquiryVoiceAssistantSheet({super.key, required this.detail});

  static Future<bool?> show(BuildContext context, InquiryDetail detail) {
    return showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => InquiryVoiceAssistantSheet(detail: detail),
    );
  }

  @override
  State<InquiryVoiceAssistantSheet> createState() => _InquiryVoiceAssistantSheetState();
}

class _InquiryVoiceAssistantSheetState extends State<InquiryVoiceAssistantSheet> {
  final AudioPlayer _player = AudioPlayer();
  final stt.SpeechToText _speech = stt.SpeechToText();

  int _index = 0;
  bool _speaking = false;
  bool _listening = false;
  bool _saving = false;
  bool _anySaved = false;
  String _transcript = '';
  String? _statusNote;

  List<InquiryQuestion> get _questions => widget.detail.questions;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _speakCurrent());
  }

  @override
  void dispose() {
    _player.dispose();
    _speech.stop();
    super.dispose();
  }

  Future<void> _speakCurrent() async {
    if (_index >= _questions.length) return;
    final q = _questions[_index];
    final lang = AppStateProvider.of(context).currentLanguage;
    final langCode = lang.contains('-') ? lang : '$lang-IN';
    setState(() {
      _speaking = true;
      _statusNote = null;
    });
    try {
      final bytes = await ApiService.speak(
        text: 'Zone ${widget.detail.inquiry.zoneId}. ${q.questionText}',
        languageCode: langCode,
      );
      if (!mounted) return;
      await _player.stop();
      await _player.play(BytesSource(bytes));
    } catch (_) {
      // Offline or TTS unavailable: continue visually
    } finally {
      if (mounted) setState(() => _speaking = false);
    }
  }

  Future<void> _toggleListen() async {
    if (_listening) {
      await _speech.stop();
      if (mounted) setState(() => _listening = false);
      return;
    }

    final ok = await _speech.initialize(
      onStatus: (s) {
        if ((s == 'done' || s == 'notListening') && mounted) {
          setState(() => _listening = false);
        }
      },
      onError: (_) {
        if (mounted) setState(() => _listening = false);
      },
    );
    if (!ok) {
      if (!mounted) return;
      setState(() => _statusNote = 'Mic unavailable — tap an answer below.');
      return;
    }

    setState(() {
      _listening = true;
      _transcript = '';
      _statusNote = 'Listening... say Yes, No, or Not sure';
    });

    await _speech.listen(
      listenFor: const Duration(seconds: 8),
      onResult: (res) {
        if (!mounted) return;
        final text = res.recognizedWords.trim();
        setState(() => _transcript = text);
        if (res.finalResult && text.isNotEmpty) {
          final mapped = _mapSpokenAnswer(text);
          if (mapped != null) {
            _submitAnswer(mapped, spokenNote: text);
          } else {
            setState(() => _statusNote = 'Heard "$text". Tap an answer below.');
          }
        }
      },
    );
  }

  String? _mapSpokenAnswer(String text) {
    final t = text.toLowerCase();
    if (t.contains('not sure') || t.contains('pata nahi') || t.contains('maybe')) {
      return 'Not sure';
    }
    if (t.contains('not applicable') || t.contains('skip')) {
      return 'Not applicable';
    }
    if (RegExp(r'\b(yes|yeah|yep|haan|ha|correct|true)\b').hasMatch(t)) {
      return 'Yes';
    }
    if (RegExp(r'\b(no|nope|nahi|na|false)\b').hasMatch(t)) {
      return 'No';
    }
    return null;
  }

  Future<void> _submitAnswer(String answer, {String? spokenNote}) async {
    if (_saving || _index >= _questions.length) return;
    final q = _questions[_index];
    final role = AppStateProvider.of(context).currentRole.toLowerCase();

    setState(() {
      _saving = true;
      _listening = false;
    });
    await _speech.stop();

    try {
      await ApiService.submitInquiryResponsesWithFallback(
        widget.detail.inquiry.id,
        [
          {
            'question_id': q.id,
            'selected_answer': answer,
            if (spokenNote != null && spokenNote.isNotEmpty)
              'additional_notes': 'Voice: $spokenNote',
            if (widget.detail.inquiry.latitude != null)
              'inspection_latitude': widget.detail.inquiry.latitude,
            if (widget.detail.inquiry.longitude != null)
              'inspection_longitude': widget.detail.inquiry.longitude,
          }
        ],
        role: role,
      );
      if (!mounted) return;
      _anySaved = true;
      if (_index + 1 < _questions.length) {
        setState(() {
          _index++;
          _saving = false;
          _transcript = '';
          _statusNote = 'Saved "$answer"';
        });
        await _speakCurrent();
      } else {
        setState(() {
          _index++;
          _saving = false;
          _statusNote = 'All answers saved!';
        });
      }
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _saving = false;
        _statusNote = 'Save failed: $e';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final done = _index >= _questions.length;
    final q = done ? null : _questions[_index];

    return Container(
      padding: EdgeInsets.fromLTRB(
        20,
        16,
        20,
        20 + MediaQuery.paddingOf(context).bottom,
      ),
      decoration: const BoxDecoration(
        color: Color(0xFF0B1F3A),
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 40,
            height: 4,
            decoration: BoxDecoration(
              color: Colors.white24,
              borderRadius: BorderRadius.circular(2),
            ),
          ),
          const SizedBox(height: 14),
          Row(
            children: [
              const Icon(Icons.graphic_eq, color: Color(0xFF60A5FA)),
              const SizedBox(width: 8),
              Text(
                done
                    ? 'Checklist Complete'
                    : 'Zone ${widget.detail.inquiry.zoneId} • ${_index + 1}/${_questions.length}',
                style: const TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.w700,
                  fontSize: 15,
                ),
              ),
              const Spacer(),
              IconButton(
                icon: const Icon(Icons.close, color: Colors.white70),
                onPressed: () => Navigator.of(context).pop(_anySaved),
              ),
            ],
          ),
          const SizedBox(height: 14),
          if (done) ...[
            const Icon(Icons.check_circle, color: Color(0xFF4ADE80), size: 48),
            const SizedBox(height: 10),
            const Text(
              'All answers saved.',
              style: TextStyle(color: Colors.white, fontSize: 17, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: () => Navigator.of(context).pop(true),
                child: const Text('Done'),
              ),
            ),
          ] else if (q != null) ...[
            Text(
              q.questionText,
              textAlign: TextAlign.center,
              style: const TextStyle(
                color: Colors.white,
                fontSize: 18,
                fontWeight: FontWeight.w700,
                height: 1.35,
              ),
            ),
            const SizedBox(height: 16),
            GestureDetector(
              onTap: _saving ? null : _toggleListen,
              child: CircleAvatar(
                radius: 34,
                backgroundColor: _listening
                    ? Colors.redAccent
                    : (_speaking ? Colors.blueAccent : const Color(0xFF1D4ED8)),
                child: Icon(
                  _listening ? Icons.mic : (_speaking ? Icons.volume_up : Icons.mic_none),
                  color: Colors.white,
                  size: 32,
                ),
              ),
            ),
            const SizedBox(height: 8),
            Text(
              _transcript.isNotEmpty
                  ? '"$_transcript"'
                  : (_statusNote ?? (_listening ? 'Listening...' : 'Tap mic or choose below')),
              style: const TextStyle(color: Colors.white70, fontSize: 12.5),
            ),
            const SizedBox(height: 16),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              alignment: WrapAlignment.center,
              children: q.answerOptions.map((opt) {
                return ActionChip(
                  label: Text(opt, style: const TextStyle(fontWeight: FontWeight.w600)),
                  backgroundColor: Colors.white,
                  onPressed: _saving ? null : () => _submitAnswer(opt),
                );
              }).toList(),
            ),
          ],
        ],
      ),
    );
  }
}
