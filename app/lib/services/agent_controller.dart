import 'dart:async';

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/foundation.dart';
import 'package:speech_to_text/speech_recognition_error.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart' as stt;

import 'api_service.dart';
import 'agent_form_bridge.dart';

class AgentMessage {
  final String id;
  final String role; // user | assistant | error
  final String text;
  final DateTime time;

  const AgentMessage({
    required this.id,
    required this.role,
    required this.text,
    required this.time,
  });
}

/// State + side effects for the Voice AI agent.
///
/// All conversation logic lives on the backend (`/agent/message`,
/// `/agent/execute`). This controller keeps the multi-turn `context`, pending
/// confirmation, speech-to-text input, text-to-speech playback and dispatches
/// UI commands to the app shell.
class AgentController extends ChangeNotifier {
  AgentController({
    this.onUiCommands,
    this.onPrefillForm,
    this.onActionCompleted,
    this.languageProvider,
  });

  /// Called with navigation/prefill/confirm commands returned by the backend.
  Future<void> Function(List<Map<String, dynamic>> commands)? onUiCommands;

  /// Called when a `prefill_form` command should open a form screen.
  void Function(String form)? onPrefillForm;

  /// Called after a confirmed write action succeeds.
  Future<void> Function()? onActionCompleted;

  /// Returns current app language code (`en`, `hi`, `mr`, ...).
  String Function()? languageProvider;

  final List<AgentMessage> _messages = [];
  List<AgentMessage> get messages => List.unmodifiable(_messages);

  bool _isSending = false;
  bool get isSending => _isSending;

  bool _isListening = false;
  bool get isListening => _isListening;

  String _partialTranscript = '';
  String get partialTranscript => _partialTranscript;

  bool _isSpeaking = false;
  bool get isSpeaking => _isSpeaking;

  bool _ttsEnabled = true;
  bool get ttsEnabled => _ttsEnabled;

  String? _error;
  String? get error => _error;

  String? _statusNote;
  String? get statusNote => _statusNote;

  Map<String, dynamic>? _context;
  Map<String, dynamic>? get context => _context;

  Map<String, dynamic>? _pendingConfirmation;
  Map<String, dynamic>? get pendingConfirmation => _pendingConfirmation;

  String? _sessionId;
  int _seq = 0;
  bool _disposed = false;

  final stt.SpeechToText _speech = stt.SpeechToText();
  bool _speechInitialized = false;
  final AudioPlayer _player = AudioPlayer();
  StreamSubscription<void>? _playerCompleteSub;

  bool _speechAvailable = true;

  void _notify() {
    if (!_disposed) notifyListeners();
  }

  void _addMessage(String role, String text) {
    _seq += 1;
    _messages.add(
      AgentMessage(
        id: 'm_${DateTime.now().microsecondsSinceEpoch}_$_seq',
        role: role,
        text: text,
        time: DateTime.now(),
      ),
    );
    if (_messages.length > 200) {
      _messages.removeRange(0, _messages.length - 200);
    }
    _notify();
  }

  void seedWelcomeIfEmpty() {
    if (_messages.isNotEmpty) return;
    _addMessage(
      'assistant',
      'Hello! I am your AgriVyaan assistant. You can ask me to add a crop, '
      'add a field, show your saved data, or open a screen. I will ask one '
      'question at a time and always confirm before saving anything.',
    );
  }

  void toggleTts() {
    _ttsEnabled = !_ttsEnabled;
    if (!_ttsEnabled) {
      unawaited(stopSpeaking());
    }
    _notify();
  }

  String _languageCode() {
    final lang = languageProvider?.call() ?? 'en';
    switch (lang) {
      case 'hi':
        return 'hi-IN';
      case 'mr':
        return 'mr-IN';
      case 'gu':
        return 'gu-IN';
      case 'pa':
        return 'pa-IN';
      case 'kn':
        return 'kn-IN';
      case 'te':
        return 'te-IN';
      default:
        return 'en-IN';
    }
  }

  String _localeId() => _languageCode().replaceAll('-', '_');

  String get _localizedHint {
    switch (languageProvider?.call() ?? 'en') {
      case 'hi':
        return 'मैं आपकी कैसे मदद कर सकता हूँ?';
      case 'mr':
        return 'मी तुम्हाला कशी मदत करू शकतो?';
      default:
        return 'How can I help you?';
    }
  }

  String get inputHint => _localizedHint;

  // -------------------------------------------------------------------------
  // Text / conversation
  // -------------------------------------------------------------------------

  Future<void> sendText(String rawText, {bool speakReply = true}) async {
    final text = rawText.trim();
    if (text.isEmpty || _isSending) return;

    _error = null;
    _statusNote = null;
    _isSending = true;
    _addMessage('user', text);
    _notify();

    try {
      final data = await ApiService.agentMessage(
        message: text,
        context: _context,
        language: languageProvider?.call() ?? 'en',
        sessionId: _sessionId,
      );
      _sessionId = (data['session_id'] ?? _sessionId)?.toString();

      final ctx = data['context'];
      _context = ctx is Map ? Map<String, dynamic>.from(ctx) : null;

      final confirmation = data['confirmation'];
      if (data['requires_confirmation'] == true && confirmation is Map) {
        _pendingConfirmation = Map<String, dynamic>.from(confirmation);
      } else {
        _pendingConfirmation = null;
      }

      final reply = (data['reply'] ?? data['reply_text'] ?? '').toString().trim();
      final cmds = _extractCommands(data);

      if (reply.isNotEmpty) {
        _addMessage('assistant', reply);
      } else {
        _addMessage(
          'assistant',
          'The assistant returned an empty reply. Please try rephrasing.',
        );
      }

      _notify();

      // Form prefilling is handled locally through the bridge first, then the
      // app shell is told about navigation / prefill commands.
      _applyPrefillCommands(cmds);
      final navigationCommands = cmds
          .where((c) => c['type'] != 'prefill_form' && c['type'] != 'confirm_action')
          .toList();
      if (navigationCommands.isNotEmpty) {
        await onUiCommands?.call(navigationCommands);
      }

      final pendingActionResult = data['result'];
      if (data['intent'] != null && data['requires_confirmation'] != true && pendingActionResult != null) {
        await onActionCompleted?.call();
      }

      if (speakReply && _ttsEnabled && reply.isNotEmpty) {
        unawaited(_speak(reply));
      }
    } on ApiException catch (e) {
      _error = e.message;
      _addMessage('error', e.message);
    } catch (e) {
      final msg = e.toString().replaceFirst('Exception: ', '');
      _error = msg;
      _addMessage('error', msg);
    } finally {
      _isSending = false;
      _notify();
    }
  }

  List<Map<String, dynamic>> _extractCommands(Map<String, dynamic> data) {
    final out = <Map<String, dynamic>>[];
    final list = data['ui_commands'];
    if (list is List) {
      for (final item in list) {
        if (item is Map) out.add(Map<String, dynamic>.from(item));
      }
    }
    final single = data['ui_command'];
    if (single is Map && out.isEmpty) {
      out.add(Map<String, dynamic>.from(single));
    }
    return out;
  }

  void _applyPrefillCommands(List<Map<String, dynamic>> commands) {
    for (final cmd in commands) {
      if (cmd['type'] != 'prefill_form') continue;
      final form = (cmd['form'] ?? '').toString();
      final values = cmd['values'];
      if (form.isEmpty || values is! Map) continue;
      final map = <String, dynamic>{};
      values.forEach((key, value) {
        if (value != null) map['$key'] = value;
      });
      AgentFormBridge.instance.apply(form, map);
      onPrefillForm?.call(form);
    }
  }

  Future<void> confirmPending() async {
    final pending = _pendingConfirmation;
    if (pending == null || _isSending) return;
    final action = (pending['action'] ?? '').toString();
    final payloadRaw = pending['payload'];
    if (action.isEmpty || payloadRaw is! Map) {
      _error = 'The pending action is incomplete. Please start again.';
      _pendingConfirmation = null;
      _notify();
      return;
    }
    final payload = Map<String, dynamic>.from(payloadRaw);

    _error = null;
    _isSending = true;
    _pendingConfirmation = null;
    _addMessage('user', 'Yes, save it.');
    _notify();

    try {
      final res = await ApiService.agentExecute(
        action: action,
        payload: payload,
        confirmed: true,
        sessionId: _sessionId,
      );
      final data = ApiService.asMap(res['data']);
      final message = (data['message'] ?? res['message'] ?? 'Saved successfully.').toString();
      _context = null;
      _addMessage('assistant', message);

      final ui = data['ui_command'];
      if (ui is Map) {
        await onUiCommands?.call([Map<String, dynamic>.from(ui)]);
      }
      await onActionCompleted?.call();

      if (_ttsEnabled) unawaited(_speak(message));
    } on ApiException catch (e) {
      _error = e.message;
      _addMessage('error', e.message);
    } catch (e) {
      final msg = e.toString().replaceFirst('Exception: ', '');
      _error = msg;
      _addMessage('error', msg);
    } finally {
      _isSending = false;
      _notify();
    }
  }

  Future<void> cancelPending() async {
    if (_pendingConfirmation == null) return;
    _pendingConfirmation = null;
    _context = null;
    _addMessage('user', 'Cancel');
    _addMessage('assistant', 'Cancelled. Nothing was saved.');
    _notify();
  }

  Future<void> resetConversation() async {
    await stopListening();
    await stopSpeaking();
    _messages.clear();
    _context = null;
    _pendingConfirmation = null;
    _error = null;
    _statusNote = null;
    seedWelcomeIfEmpty();
    _notify();
  }

  // -------------------------------------------------------------------------
  // Speech to text (on-device)
  // -------------------------------------------------------------------------

  Future<void> toggleListening() async {
    if (_isListening) {
      await stopListening();
    } else {
      await startListening();
    }
  }

  Future<void> startListening() async {
    if (_isSending || _isListening) return;
    _error = null;
    _statusNote = null;

    if (!_speechAvailable) {
      _error =
          'Voice input is not available on this device. Please type your message below.';
      _notify();
      return;
    }

    try {
      if (!_speechInitialized) {
        _speechInitialized = await _speech.initialize(
          onStatus: _onSpeechStatus,
          onError: _onSpeechError,
        );
      }
      if (!_speechInitialized) {
        _speechAvailable = false;
        _error =
            'Microphone permission is needed for voice input. You can still type your message.';
        _notify();
        return;
      }

      _partialTranscript = '';
      _isListening = true;
      _notify();

      await _speech.listen(
        localeId: _localeId(),
        listenFor: const Duration(seconds: 20),
        pauseFor: const Duration(seconds: 3),
        partialResults: true,
        cancelOnError: true,
        onResult: _onSpeechResult,
      );
    } catch (e) {
      _isListening = false;
      _speechInitialized = false;
      _error =
          'Could not start voice input (${e.toString().split('\n').first}). Please type your message instead.';
      _notify();
    }
  }

  void _onSpeechResult(SpeechRecognitionResult result) {
    _partialTranscript = result.recognizedWords;
    _notify();
    if (result.finalResult) {
      final text = result.recognizedWords.trim();
      unawaited(_finishListeningAndSend(text));
    }
  }

  void _onSpeechStatus(String status) {
    if (status == 'done' || status == 'notListening') {
      if (_isListening) {
        final text = _partialTranscript.trim();
        _isListening = false;
        _notify();
        if (text.isNotEmpty && status == 'done') {
          unawaited(sendText(text));
        }
      }
    }
  }

  void _onSpeechError(SpeechRecognitionError error) {
    _isListening = false;
    _partialTranscript = '';
    final permanent = error.permanent;
    _error = permanent
        ? 'Voice input error: ${error.errorMsg}. Please type your message instead.'
        : 'I did not catch that. Tap the mic and try again, or type your message.';
    _speechInitialized = !permanent ? _speechInitialized : false;
    _notify();
  }

  Future<void> _finishListeningAndSend(String text) async {
    if (_isListening) {
      try {
        await _speech.stop();
      } catch (_) {}
    }
    _isListening = false;
    _notify();
    if (text.isNotEmpty) {
      await sendText(text);
    }
  }

  Future<void> stopListening() async {
    if (!_isListening) return;
    try {
      await _speech.stop();
    } catch (_) {}
    _isListening = false;
    _partialTranscript = '';
    _notify();
  }

  // -------------------------------------------------------------------------
  // Text to speech (backend /agent/speak)
  // -------------------------------------------------------------------------

  Future<void> _speak(String text) async {
    if (!_ttsEnabled || text.trim().isEmpty) return;
    try {
      await stopSpeaking();
      _isSpeaking = true;
      _notify();
      final bytes = await ApiService.speak(
        text: text.trim(),
        languageCode: _languageCode(),
      );
      await _player.play(BytesSource(bytes));
      _statusNote = null;
    } on ApiException catch (e) {
      _statusNote = e.message;
    } catch (_) {
      _statusNote = 'Voice playback is unavailable. The reply is shown as text.';
    } finally {
      _isSpeaking = false;
      _notify();
    }
  }

  Future<void> stopSpeaking() async {
    try {
      await _player.stop();
    } catch (_) {}
    _isSpeaking = false;
    _notify();
  }

  @override
  void dispose() {
    _disposed = true;
    _playerCompleteSub?.cancel();
    try {
      _speech.stop();
    } catch (_) {}
    try {
      _player.dispose();
    } catch (_) {}
    super.dispose();
  }
}
