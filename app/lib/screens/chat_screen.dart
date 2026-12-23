import 'dart:async';
import 'dart:io';
import 'dart:math' as math;
import 'dart:ui';

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:speech_to_text/speech_recognition_error.dart';
import 'package:speech_to_text/speech_to_text.dart' as stt;

import '../models/models.dart';
import '../services/api_service.dart';
import '../services/app_shell_controller.dart';
import '../services/app_state.dart';
import '../services/sarvam_service.dart';

class LanguageOption {
  final String name;
  final String nativeName;
  final String code;

  const LanguageOption({
    required this.name,
    required this.nativeName,
    required this.code,
  });
}

class ChatScreen extends StatefulWidget {
  final String? prefilledPrompt;

  const ChatScreen({super.key, this.prefilledPrompt});

  /// Smooth circular reveal that grows from the bottom centre over the current
  /// screen. The route stays non-opaque so the previous page remains visible
  /// around the circle during both opening and closing.
  static Route<void> route({String? prefilledPrompt}) {
    return PageRouteBuilder<void>(
      opaque: false,
      barrierColor: Colors.transparent,
      barrierDismissible: false,
      transitionDuration: const Duration(milliseconds: 620),
      reverseTransitionDuration: const Duration(milliseconds: 420),
      pageBuilder: (context, animation, secondaryAnimation) =>
          ChatScreen(prefilledPrompt: prefilledPrompt),
      transitionsBuilder: (context, animation, secondaryAnimation, child) {
        final curved = CurvedAnimation(
          parent: animation,
          curve: Curves.easeOutQuart,
          reverseCurve: Curves.easeInCubic,
        );
        return AnimatedBuilder(
          animation: curved,
          child: child,
          builder: (context, child) {
            final progress = curved.value.clamp(0.0, 1.0);
            return ClipPath(
              clipper: BottomCircleRevealClipper(progress: progress),
              clipBehavior: Clip.antiAlias,
              child: child,
            );
          },
        );
      },
    );
  }

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> with TickerProviderStateMixin {
  static const Color _bgDeepDark = Color(0xFF04101F);
  static const Color _bgMidDark = Color(0xFF0B1F3A);
  static const Color _glowGreenLight = Color(0xFF60A5FA);
  static const Color _glowGreenMid = Color(0xFF1D4ED8);
  static const MethodChannel _screenChannel = MethodChannel(
    'com.example.app/screen',
  );

  late final AnimationController _glowController;
  late final AnimationController _voiceWaveController;
  final stt.SpeechToText _speech = stt.SpeechToText();
  bool _isListening = false;
  bool _isStartingListen = false;
  bool _speechInitialized = false;
  int _listenGeneration = 0;
  int _activeListenGeneration = 0;
  int _listenFailureCount = 0;
  bool _turnCaptured = false;
  bool _usingSystemLocale = false;
  Timer? _listenWatchdogTimer;
  bool _permissionPromptShown = false;
  String _lastRecognizedWords = '';
  String _bookingStep = 'idle';
  String _bookingFieldId = '';
  String _bookingFieldName = '';
  String _bookingDate = '';
  String _bookingTime = '';

  String _addFieldStep = 'idle';
  String _newFieldName = '';
  String _newFieldCrop = '';
  double _newFieldArea = 2.0;
  String _newFieldLocation = '';

  String _addCropStep = 'idle';
  String _newCropName = '';
  String _newCropPlotName = '';

  late final FixedExtentScrollController _wheelController;
  final TextEditingController _chatController = TextEditingController();
  static final AudioPlayer _sharedAudioPlayer = AudioPlayer();
  AudioPlayer get _audioPlayer => _sharedAudioPlayer;
  final SarvamService _sarvamService = SarvamService();
  bool _showTextChat = false;

  List<String> _allWords = [];
  int _visibleWordCount = 0;
  Timer? _wordRevealTimer;

  bool _isSpeakerOn = true;
  bool _handsFree = true;
  bool _showQuickActions = true;
  Timer? _listenRestartTimer;
  bool _isAiSpeaking = false;
  bool _isLoadingSpeech = false;
  bool _isAgentThinking = false;
  Map<String, dynamic>? _agentContext;
  final String _agentSessionId =
      'voice_${DateTime.now().microsecondsSinceEpoch}';
  bool _isClosing = false;
  bool _isSelectingLanguage = false;
  bool _isProcessingSpeech = false;
  int _speechRequestId = 0;

  String _selectedLanguage = 'English';
  int _focusedLanguageIndex = 0;

  bool get _isCallListening =>
      !_isClosing &&
      !_isSelectingLanguage &&
      !_isAgentThinking &&
      !_isLoadingSpeech &&
      !_isAiSpeaking &&
      (_isListening || _handsFree);

  static const List<LanguageOption> _languages = [
    LanguageOption(name: 'English', nativeName: 'English', code: 'en'),
    LanguageOption(name: 'Hindi', nativeName: 'हिन्दी', code: 'hi'),
    LanguageOption(name: 'Marathi', nativeName: 'मराठी', code: 'mr'),
    LanguageOption(name: 'Gujarati', nativeName: 'ગુજરાતી', code: 'gu'),
    LanguageOption(name: 'Punjabi', nativeName: 'ਪੰਜਾਬੀ', code: 'pa'),
    LanguageOption(name: 'Tamil', nativeName: 'à®¤à®®à®¿à®´à¯', code: 'ta'),
    LanguageOption(name: 'Telugu', nativeName: 'తెలుగు', code: 'te'),
    LanguageOption(name: 'Kannada', nativeName: 'ಕನ್ನಡ', code: 'kn'),
  ];

  static const Map<String, String> _welcomePrompts = {
    'English':
        'Hello! I can help with your crops, soil health, or drone scans.',
    'Hindi': 'नमस्ते! मैं आपकी फसल, मिट्टी और ड्रोन स्कैन में मदद कर सकता हूँ।',
    'Marathi':
        'नमस्कार! मी तुमचे पीक, माती आणि ड्रोन स्कॅन याबद्दल मदत करू शकतो.',
    'Gujarati':
        'નમસ્તે! હું તમારા પાક, જમીન અને ડ્રોન સ્કેનમાં મદદ કરી શકું છું.',
    'Punjabi': 'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ ਤੁਹਾਡੀ ਫ਼ਸਲ, ਮਿੱਟੀ ਅਤੇ ਡਰੋਨ ਸਕੈਨ ਵਿੱਚ ਮਦਦ ਕਰ ਸਕਦਾ ਹਾਂ।',
    'Tamil': 'à®µà®£à®•à¯à®•à®®à¯! à®‰à®™à¯à®•à®³à¯ à®ªà®¯à®¿à®°à¯, à®®à®£à¯ à®µà®³à®®à¯ à®®à®±à¯à®±à¯à®®à¯ à®Ÿà¯à®°à¯‹à®©à¯ à®¸à¯à®•à¯‡à®©à¯ à®•à¯à®±à®¿à®¤à¯à®¤à¯ à®‰à®¤à®µà¯à®•à®¿à®±à¯‡à®©à¯.',
    'Telugu':
        'నమస్కారం! మీ పంటలు, నేల ఆరోగ్యం, డ్రోన్ స్కాన్‌లలో సహాయం చేస్తాను.',
    'Kannada': 'ನಮಸ್ಕಾರ! ನಿಮ್ಮ ಬೆಳೆ, ಮಣ್ಣು ಮತ್ತು ಡ್ರೋನ್ ಸ್ಕ್ಯಾನ್ ಕುರಿತು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.',
  };

  @override
  void initState() {
    super.initState();

    _wheelController = FixedExtentScrollController(initialItem: 0);

    // Use a transient ducking audio context so TTS does not permanently take
    // microphone/audio focus away from the speech recognizer.
    unawaited(_configureAudioContext());

    _audioPlayer.onPlayerStateChanged.listen((state) {
      if (!mounted) return;
      final playing = state == PlayerState.playing;
      if (_isAiSpeaking != playing) {
        setState(() => _isAiSpeaking = playing);
      }
      if ((state == PlayerState.stopped || state == PlayerState.completed) &&
          !_isLoadingSpeech &&
          !_isAgentThinking) {
        _scheduleNextListen(delayMs: 700);
      }
    });
    _audioPlayer.onPlayerComplete.listen((_) {
      if (!mounted) return;
      if (_isAiSpeaking) setState(() => _isAiSpeaking = false);
      if (!_isLoadingSpeech && !_isAgentThinking) {
        _scheduleNextListen(delayMs: 700);
      }
    });

    _glowController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 5200),
    )..repeat();

    _voiceWaveController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1400),
    )..repeat(reverse: true);

    // Keep the live call screen awake while the agent is working or speaking.
    unawaited(_setKeepScreenOn(true));

    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final appState = AppStateProvider.of(context);
      final language = _languages.firstWhere(
        (option) => option.code == appState.currentLanguage,
        orElse: () => _languages.first,
      );
      setState(() => _selectedLanguage = language.name);
      _playSpeech(
        widget.prefilledPrompt ?? _welcomePrompts[language.name]!,
        language.code,
      );
    });
  }

  @override
  void dispose() {
    _speechRequestId++;
    _listenGeneration++;
    _handsFree = false;
    _listenRestartTimer?.cancel();
    _listenWatchdogTimer?.cancel();
    _wordRevealTimer?.cancel();
    unawaited(_speech.cancel().catchError((_) {}));
    unawaited(_setKeepScreenOn(false));
    _chatController.dispose();
    _wheelController.dispose();
    _glowController.dispose();
    _voiceWaveController.dispose();
    super.dispose();
  }

  Future<void> _setKeepScreenOn(bool enabled) async {
    try {
      await _screenChannel.invokeMethod<void>('setKeepScreenOn', {
        'enabled': enabled,
      });
    } catch (_) {
      // Non-Android platforms do not register this channel.
    }
  }

  Future<void> _configureAudioContext() async {
    try {
      final context = AudioContextConfig(
        focus: AudioContextConfigFocus.gain,
        route: AudioContextConfigRoute.system,
        stayAwake: false,
      ).build();
      await _audioPlayer.setAudioContext(context);
      await _audioPlayer.setVolume(1.0);
    } catch (_) {}
  }

  Future<void> _playSpeech(String text, String languageCode) async {
    final trimmedText = text.trim();
    if (trimmedText.isEmpty) return;

    // Any new assistant reply cancels a pending speech session silently.
    await _cancelListeningSilently();
    final requestId = ++_speechRequestId;
    if (!mounted) return;
    setState(() {
      _isLoadingSpeech = true;
      _isAiSpeaking = false;
      _showTranscriptText(trimmedText, animate: true);
    });

    try {
      debugPrint('[TTS] Request started (lang=$languageCode, len=${trimmedText.length})');
      try {
        await _audioPlayer.stop();
        await _screenChannel.invokeMethod<void>('stopSpeaking').catchError((_) {});
      } catch (_) {}
      final audio = await _sarvamService
          .textToSpeech(text: trimmedText, languageCode: languageCode)
          .timeout(const Duration(seconds: 15));
      if (!mounted || requestId != _speechRequestId) return;
      if (audio == null || audio.isEmpty) {
        throw const SarvamApiException('Sarvam returned no speech audio.');
      }
      debugPrint('[TTS] Sarvam audio received (${audio.length} bytes)');
      await _audioPlayer.setVolume(1.0);
      try {
        final tempFile = File(
          '${Directory.systemTemp.path}/agrivyaan_tts_$requestId.wav',
        );
        await tempFile.writeAsBytes(audio, flush: true);
        await _audioPlayer.play(DeviceFileSource(tempFile.path));
        debugPrint('[TTS] Speech started (DeviceFileSource)');
      } catch (fileErr) {
        debugPrint('[TTS] DeviceFileSource failed ($fileErr), trying BytesSource');
        await _audioPlayer.play(BytesSource(audio, mimeType: 'audio/wav'));
        debugPrint('[TTS] Speech started (BytesSource)');
      }
    } catch (error, stack) {
      debugPrint('[TTS] Sarvam TTS error: $error\n$stack');
      final errStr = error.toString().toLowerCase();
      if (mounted &&
          (errStr.contains('429') ||
              errStr.contains('limit') ||
              errStr.contains('quota'))) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Voice API limit reached. Using device voice.'),
            duration: Duration(seconds: 3),
          ),
        );
      }
      if (mounted && requestId == _speechRequestId) {
        final nativeOk = await _speakWithNativeTts(trimmedText, languageCode);
        if (nativeOk) {
          debugPrint('[TTS] Native Android TTS started');
          if (mounted && requestId == _speechRequestId) {
            setState(() => _isAiSpeaking = true);
          }
          final ms = (trimmedText.split(RegExp(r'\s+')).length * 360).clamp(
            1800,
            15000,
          );
          await Future<void>.delayed(Duration(milliseconds: ms));
          if (mounted && requestId == _speechRequestId) {
            setState(() => _isAiSpeaking = false);
          }
          debugPrint('[TTS] Native Android TTS completed');
        } else if (mounted) {
          debugPrint('[TTS] Native Android TTS unavailable');
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text('Voice playback unavailable on this device.'),
              duration: Duration(seconds: 3),
            ),
          );
        }
      }
    } finally {
      if (mounted && requestId == _speechRequestId) {
        setState(() => _isLoadingSpeech = false);
        if (_audioPlayer.state != PlayerState.playing && !_isAiSpeaking) {
          _scheduleNextListen(delayMs: 700);
        }
      }
    }
  }

  Future<bool> _speakWithNativeTts(String text, String languageCode) async {
    try {
      debugPrint('[TTS] Falling back to Android native TTS ($languageCode)');
      final ok = await _screenChannel
          .invokeMethod<bool>('speakText', {
            'text': text,
            'language': languageCode,
          })
          .timeout(const Duration(seconds: 10));
      return ok == true;
    } catch (e) {
      debugPrint('[TTS] Native TTS invoke failed: $e');
      return false;
    }
  }

  /// Hands-free "call" behaviour: after the assistant finishes speaking (or a
  /// turn fails), listen again automatically unless the farmer stopped it.
  void _scheduleNextListen({int? delayMs}) {
    _listenRestartTimer?.cancel();
    if (!mounted || !_handsFree || _isClosing || _isSelectingLanguage) return;
    final delay = delayMs ?? 650;
    _listenRestartTimer = Timer(Duration(milliseconds: delay), () {
      if (!mounted ||
          !_handsFree ||
          _isClosing ||
          _isSelectingLanguage ||
          _isListening ||
          _isAgentThinking ||
          _isLoadingSpeech ||
          _isAiSpeaking ||
          _audioPlayer.state == PlayerState.playing) {
        return;
      }
      if (_isStartingListen) {
        // A previous listen() is still settling; check again shortly instead
        // of abandoning the hands-free loop.
        _scheduleNextListen(delayMs: 200);
        return;
      }
      unawaited(_startListening());
    });
  }

  Future<void> _cancelListeningSilently() async {
    _listenGeneration++;
    _listenRestartTimer?.cancel();
    _listenWatchdogTimer?.cancel();
    _wordRevealTimer?.cancel();
    _turnCaptured = true;
    if (_isListening) {
      if (mounted) setState(() => _isListening = false);
    } else {
      _isListening = false;
    }
    if (_speechInitialized) {
      try {
        await _speech.cancel();
      } catch (_) {}
    }
  }

  Future<void> _toggleHandsFree() async {
    HapticFeedback.selectionClick();
    final enabled = !_handsFree;
    if (mounted) setState(() => _handsFree = enabled);
    if (!enabled) {
      await _cancelListeningSilently();
      return;
    }
    // A fresh toggle should retry immediately from the selected language.
    _usingSystemLocale = false;
    _listenFailureCount = 0;
    _scheduleNextListen(delayMs: 300);
  }

  Future<void> _handleClose() async {
    if (_isClosing) return;
    _isClosing = true;
    _handsFree = false;
    _listenRestartTimer?.cancel();
    _listenWatchdogTimer?.cancel();
    _wordRevealTimer?.cancel();
    HapticFeedback.lightImpact();
    _speechRequestId++;
    await _cancelListeningSilently();
    try {
      await _audioPlayer.stop();
    } catch (_) {}
    try {
      await _screenChannel.invokeMethod<void>('stopSpeaking');
    } catch (_) {}
    await _setKeepScreenOn(false);
    if (mounted) {
      Navigator.of(context).pop();
    }
  }

  void _toggleInlineLanguagePicker() {
    HapticFeedback.selectionClick();
    final currentIdx = math.max(
      0,
      _languages.indexWhere((l) => l.name == _selectedLanguage),
    );
    final opening = !_isSelectingLanguage;
    if (opening) {
      unawaited(_cancelListeningSilently());
    }

    setState(() {
      _isSelectingLanguage = opening;
      _focusedLanguageIndex = currentIdx;
    });

    if (opening) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_wheelController.hasClients) {
          _wheelController.jumpToItem(currentIdx);
        }
      });
    } else if (_handsFree) {
      _scheduleNextListen(delayMs: 350);
    }
  }

  void _confirmLanguageSelection(AppState appState) {
    HapticFeedback.mediumImpact();
    final chosen = _languages[_focusedLanguageIndex];
    _usingSystemLocale = false;
    _listenFailureCount = 0;

    setState(() {
      _selectedLanguage = chosen.name;
      _isSelectingLanguage = false;
    });

    appState.setLanguage(chosen.code);

    _playSpeech(
      _welcomePrompts[chosen.name] ?? _welcomePrompts['English']!,
      chosen.code,
    );
  }

  Future<void> _toggleSpeaker() async {
    HapticFeedback.selectionClick();
    final speakerOn = !_isSpeakerOn;
    setState(() {
      _isSpeakerOn = speakerOn;
    });
    await _audioPlayer.setVolume(speakerOn ? 1 : 0);
  }

  Future<void> _onCenterVoiceAction() async {
    HapticFeedback.mediumImpact();
    if (_isSelectingLanguage) {
      setState(() {
        _isSelectingLanguage = false;
      });
      if (_handsFree) _scheduleNextListen(delayMs: 300);
      return;
    }

    if (_isListening) {
      // Finish the current turn now. Hands-free stays enabled so the call
      // continues automatically after the assistant replies.
      _showQuickActions = false;
      await _stopListeningAndProcess();
      return;
    }

    if (_isAgentThinking) return;

    _handsFree = true;
    _showQuickActions = true;
    _listenFailureCount = 0;
    _listenRestartTimer?.cancel();
    if (_isAiSpeaking || _isLoadingSpeech) {
      _speechRequestId++;
      try {
        await _audioPlayer.stop();
      } catch (_) {}
      try {
        await _screenChannel.invokeMethod<void>('stopSpeaking');
      } catch (_) {}
      if (mounted) {
        setState(() {
          _isAiSpeaking = false;
          _isLoadingSpeech = false;
        });
      }
      // One tap on the mic should interrupt the assistant and start listening
      // immediately instead of only stopping playback.
      await _startListening(showOptions: true);
      return;
    }

    if (_isStartingListen) {
      // Let the in-flight start finish; the UI already shows live-call state.
      return;
    }
    await _startListening(showOptions: true);
  }

  void _showTranscriptText(String text, {bool animate = false}) {
    final trimmed = text.trim();
    final words = trimmed.isEmpty ? const <String>[] : trimmed.split(RegExp(r'\s+'));
    _wordRevealTimer?.cancel();
    _allWords = words;
    if (!animate || words.isEmpty) {
      _visibleWordCount = words.length;
      return;
    }
    _visibleWordCount = 0;
    _wordRevealTimer = Timer.periodic(const Duration(milliseconds: 90), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      if (_visibleWordCount >= _allWords.length) {
        timer.cancel();
        return;
      }
      setState(() {
        _visibleWordCount = math.min(_visibleWordCount + 1, _allWords.length);
      });
      if (_visibleWordCount >= _allWords.length) {
        timer.cancel();
      }
    });
  }

  Future<void> _startListening({bool showOptions = false}) async {
    if (!mounted ||
        _isClosing ||
        _isStartingListen ||
        _isListening ||
        _isAgentThinking ||
        _isLoadingSpeech ||
        _isAiSpeaking ||
        _audioPlayer.state == PlayerState.playing) {
      return;
    }
    _listenRestartTimer?.cancel();
    final language = _languages.firstWhere(
      (option) => option.name == _selectedLanguage,
      orElse: () => _languages.first,
    );

    final generation = ++_listenGeneration;
    _isStartingListen = true;
    try {
      if (!_speechInitialized) {
        final initialized = await _speech.initialize(
          onStatus: _handleSpeechStatus,
          onError: _handleSpeechError,
        );
        if (!mounted || generation != _listenGeneration || _isClosing) {
          return;
        }
        _speechInitialized = initialized;
      }

      if (!_speechInitialized) {
        _handsFree = false;
        _permissionPromptShown = true;
        if (mounted) {
          setState(() {
            _showTranscriptText('Tap the mic to allow microphone access.');
          });
          ScaffoldMessenger.of(context)
            ..hideCurrentSnackBar()
            ..showSnackBar(
              const SnackBar(
                content: Text(
                  'Microphone permission is required for voice input.',
                ),
              ),
            );
        }
        return;
      }

      String? matchedLocale;
      if (!_usingSystemLocale) {
        try {
          final locales = await _speech.locales();
          final wanted = language.code.replaceAll('-', '_').toLowerCase();
          final languageRoot = wanted.split('_').first;
          for (final loc in locales) {
            final id = loc.localeId.toLowerCase();
            if (id == wanted ||
                id.startsWith('${languageRoot}_') ||
                id.startsWith('$languageRoot-')) {
              matchedLocale = loc.localeId;
              break;
            }
          }
        } catch (_) {}
      }

      if (!mounted ||
          generation != _listenGeneration ||
          _isClosing ||
          _isAgentThinking ||
          _isAiSpeaking ||
          _isLoadingSpeech ||
          _audioPlayer.state == PlayerState.playing) {
        return;
      }

      _lastRecognizedWords = '';
      _turnCaptured = false;
      _activeListenGeneration = generation;
      try {
        if (_speech.isListening) {
          await _speech.cancel();
        }
      } catch (_) {}
      if (mounted) {
        setState(() {
          _isListening = true;
          if (showOptions) _showQuickActions = true;
          if (showOptions || _allWords.isEmpty) {
            _showTranscriptText('Listening...');
          }
        });
      }
      _listenWatchdogTimer?.cancel();
      _listenWatchdogTimer = Timer(const Duration(seconds: 52), () {
        if (!mounted ||
            generation != _listenGeneration ||
            generation != _activeListenGeneration ||
            !_isListening) {
          return;
        }
        _handleListenTimeout();
      });

      try {
        await _speech.listen(
          listenOptions: stt.SpeechListenOptions(
            localeId: matchedLocale,
            listenFor: const Duration(seconds: 45),
            pauseFor: const Duration(seconds: 5),
            partialResults: true,
            cancelOnError: false,
            listenMode: stt.ListenMode.dictation,
          ),
          onResult: (result) {
            if (!mounted ||
                generation != _listenGeneration ||
                !_isListening ||
                _turnCaptured) {
              return;
            }
            final words = result.recognizedWords.trim();
            if (words.isNotEmpty) {
              _listenFailureCount = 0;
              setState(() {
                _lastRecognizedWords = result.recognizedWords;
                _showTranscriptText(words);
              });
            }
            if (result.finalResult && words.isNotEmpty) {
              unawaited(_finishCurrentTurnAndProcess());
            }
          },
        );
      } catch (error) {
        if (!mounted || generation != _listenGeneration) return;
        debugPrint('Speech listen failed: $error');
        _handleTransientListenFailure();
      }
    } catch (error) {
      debugPrint('Speech initialization failed: $error');
      if (mounted && generation == _listenGeneration) {
        _handleTransientListenFailure();
      }
    } finally {
      _isStartingListen = false;
    }
  }

  void _handleSpeechStatus(String status) {
    if (!mounted || _isClosing) return;
    if (_turnCaptured) return;
    // Ignore stale callbacks from an older native recognizer session.
    if (_activeListenGeneration != _listenGeneration) return;
    if (status != 'done' && status != 'notListening') return;
    if (_lastRecognizedWords.trim().isNotEmpty) {
      unawaited(_finishCurrentTurnAndProcess());
    } else {
      unawaited(_onEmptyListenEnd());
    }
  }

  void _handleSpeechError(SpeechRecognitionError error) {
    if (!mounted || _isClosing) return;
    if (_activeListenGeneration != _listenGeneration) return;
    final msg = error.errorMsg.toLowerCase();
    final isPermission =
        msg.contains('permission') ||
        msg.contains('denied') ||
        msg.contains('not_allowed') ||
        msg.contains('insufficient');
    final isLanguage =
        msg.contains('language') ||
        msg.contains('locale') ||
        msg.contains('not_supported') ||
        msg.contains('unsupported');
    final isNoMatch =
        msg.contains('no_match') || msg.contains('speech_timeout');

    if (!_turnCaptured &&
        _lastRecognizedWords.trim().isNotEmpty &&
        !isPermission &&
        !isLanguage) {
      // Some Android engines report an error after delivering useful partial
      // speech. Process what the farmer actually said instead of dropping it.
      unawaited(_finishCurrentTurnAndProcess());
      return;
    }

    if (isLanguage && !_usingSystemLocale) {
      // The selected language pack may not be installed. Fall back to the
      // device's default recognizer without ending the call.
      _usingSystemLocale = true;
      _listenGeneration++;
      _turnCaptured = true;
      _listenWatchdogTimer?.cancel();
      if (mounted) setState(() => _isListening = false);
      _scheduleNextListen(delayMs: 350);
      return;
    }

    if (isPermission) {
      _listenGeneration++;
      _turnCaptured = true;
      _listenWatchdogTimer?.cancel();
      if (mounted) {
        setState(() {
          _isListening = false;
          _handsFree = false;
          _showTranscriptText('Tap the mic to allow microphone access.');
        });
      }
      if (!_permissionPromptShown) {
        _permissionPromptShown = true;
        ScaffoldMessenger.of(context)
          ..hideCurrentSnackBar()
          ..showSnackBar(
            const SnackBar(
              content: Text(
                'Microphone permission is required for voice input.',
              ),
            ),
          );
      }
      return;
    }

    _listenGeneration++;
    _turnCaptured = true;
    _listenWatchdogTimer?.cancel();
    if (mounted) setState(() => _isListening = false);
    if (isNoMatch) {
      _scheduleNextListen(delayMs: 450);
      return;
    }
    _handleTransientListenFailure();
  }

  void _handleTransientListenFailure() {
    _listenGeneration++;
    _turnCaptured = true;
    _listenWatchdogTimer?.cancel();
    if (mounted && _isListening) {
      setState(() => _isListening = false);
    } else {
      _isListening = false;
    }
    _listenFailureCount++;
    if (_handsFree && !_isClosing) {
      final delay = (800 * (1 << math.min(_listenFailureCount - 1, 3)))
          .clamp(800, 5000)
          .toInt();
      _scheduleNextListen(delayMs: delay);
    }
  }

  void _handleListenTimeout() {
    if (!_isListening || _turnCaptured) return;
    if (_lastRecognizedWords.trim().isNotEmpty) {
      unawaited(_finishCurrentTurnAndProcess());
    } else {
      unawaited(_onEmptyListenEnd());
    }
  }

  Future<void> _onEmptyListenEnd() async {
    if (!mounted || _turnCaptured) return;
    _turnCaptured = true;
    _listenGeneration++;
    _listenWatchdogTimer?.cancel();
    if (mounted) setState(() => _isListening = false);
    if (_speechInitialized) {
      try {
        await _speech.cancel();
      } catch (_) {}
    }
    if (!mounted || _isClosing) return;
    if (_handsFree) {
      _scheduleNextListen(delayMs: 450);
    } else if (_allWords.isEmpty) {
      setState(() {
        _showTranscriptText("I didn't catch that. Tap the mic to talk again.");
      });
    }
  }

  Future<void> _stopListeningAndProcess() async {
    await _finishCurrentTurnAndProcess();
  }

  Future<void> _finishCurrentTurnAndProcess() async {
    if (!mounted || _isProcessingSpeech || _turnCaptured) return;
    final spoken = _lastRecognizedWords.trim();
    if (spoken.isEmpty) {
      await _onEmptyListenEnd();
      return;
    }

    _turnCaptured = true;
    _isProcessingSpeech = true;
    _listenGeneration++;
    _listenRestartTimer?.cancel();
    _listenWatchdogTimer?.cancel();
    _wordRevealTimer?.cancel();
    if (mounted) setState(() => _isListening = false);

    try {
      if (_speechInitialized) {
        try {
          await _speech.stop();
        } catch (_) {}
      }
      if (!mounted) return;
      await _handleUserVoiceInput(spoken);
    } finally {
      _isProcessingSpeech = false;
    }
  }

  Future<void> _handleUserVoiceInput(String spokenText) async {
    if (_isAgentThinking) return;
    final appState = AppStateProvider.of(context);
    final language = _languages.firstWhere(
      (option) => option.name == _selectedLanguage,
      orElse: () => _languages.first,
    );

    final normalized = spokenText.toLowerCase().trim();
    if (_isStopVoiceCommand(normalized)) {
      _handsFree = false;
      await _cancelListeningSilently();
      await _speakEnglish(
        'Voice assistant paused. Tap the mic when you want to talk again.',
        language,
      );
      return;
    }
    if (_isCloseVoiceCommand(normalized)) {
      await _handleClose();
      return;
    }

    // Crop adding is handled locally first so it never asks for a field and
    // still works when the backend is slow or offline.
    if (await _handleLocalCropVoice(spokenText, appState, language)) {
      return;
    }

    final localNav = _detectLocalNavigation(spokenText);
    if (localNav != null) {
      await _speakEnglish('Opening ${localNav.label}.', language);
      await _navigateToTab(localNav.tab, message: 'Opening ${localNav.label}');
      return;
    }

    if (mounted) {
      setState(() {
        _isAgentThinking = true;
        _allWords = const ['Thinking...'];
        _visibleWordCount = 1;
      });
    }

    // Demo mode and sessions without a bearer token must never hit protected
    // /agent/message endpoints; use the public/local assistant instead.
    final accessToken = appState.isLocalDemo
        ? null
        : await ApiService.getAccessToken();
    if (accessToken == null || accessToken.isEmpty) {
      if (mounted) setState(() => _isAgentThinking = false);
      await _handleLegacyLocalInput(spokenText, appState, language);
      return;
    }

    try {
      final data = await _requestAgentReply(spokenText, language);
      if (data != null) {
        await _handleAgentResponse(
          data,
          language,
          appState,
          originalMessage: spokenText,
        );
        return;
      }
    } on ApiException catch (e) {
      // Network/config/auth failures fall back to the local helper. Real
      // backend rejections (e.g. missing migration, validation) are spoken so
      // the farmer knows the action was not saved.
      final canFallback =
          e.isNetwork ||
          e.isUnauthorized ||
          e.code == 'missing_auth' ||
          e.statusCode == null ||
          e.statusCode == 401 ||
          e.statusCode == 404 ||
          e.statusCode == 405 ||
          (e.statusCode ?? 0) >= 500;
      if (!canFallback) {
        await _speakEnglish(
          'I could not complete that. ${e.message}',
          language,
        );
        return;
      }
    } catch (_) {
      // Unexpected error: try the local legacy flow below.
    } finally {
      if (mounted) {
        setState(() => _isAgentThinking = false);
        if (_handsFree &&
            !_isAiSpeaking &&
            !_isLoadingSpeech &&
            !_isListening &&
            _audioPlayer.state != PlayerState.playing) {
          _scheduleNextListen(delayMs: 650);
        }
      }
    }

    await _handleLegacyLocalInput(spokenText, appState, language);
  }

  bool _isCropPhrase(String s) {
    final lower = s.toLowerCase().trim();
    if (lower.isEmpty) return false;
    if (lower.contains('crop health') ||
        lower.contains('my crop') ||
        lower.contains('water map')) {
      return false;
    }
    if (lower.contains('field') ||
        lower.contains('plot') ||
        lower.contains('farm')) {
      return false;
    }
    final hasVerb = RegExp(
      r'\b(add|create|new|record|register|sow|sowed|sown|plant|planted)\b',
    ).hasMatch(lower);
    if (!hasVerb) return false;
    final hasCropWord = RegExp(r'\bcrop\b|\bfasal\b|\bfasl\b').hasMatch(lower);
    final hasCropName = RegExp(
      r'\b(wheat|rice|paddy|maize|corn|cotton|soybean|soya|sugarcane|potato|tomato|onion|gram|chickpea|lentil|mustard|groundnut|peanut|bajra|jowar|barley|millet|banana|mango|grapes|turmeric|chilli|chili|okra|brinjal|cabbage|cauliflower|beans|pea|peas|sesame|castor|sunflower|jute|tea|coffee|rubber|ginger)\b',
    ).hasMatch(lower);
    return hasCropWord || hasCropName;
  }

  String _cleanVoiceCropName(String text) {
    var value = text.trim();
    value = value.replaceFirst(
      RegExp(
        r'^(?:it is|it\x27s|its|the crop is|crop is|i grow|growing|we grow|add|create|new|please)\s+',
        caseSensitive: false,
      ),
      '',
    );
    value = value.replaceFirst(RegExp(r'\s+crop$', caseSensitive: false), '');
    value = value.replaceAll(RegExp(r'[^A-Za-z ]'), ' ').trim();
    if (value.isEmpty) return '';
    final lower = value.toLowerCase();
    if (const {
      'crop',
      'a',
      'an',
      'the',
      'new',
      'skip',
      'cancel',
      'yes',
      'no',
    }.contains(lower)) {
      return '';
    }
    return value
        .split(RegExp(r'\s+'))
        .map(
          (w) => w.isEmpty
              ? w
              : '${w[0].toUpperCase()}${w.substring(1).toLowerCase()}',
        )
        .join(' ');
  }

  String? _extractVoiceCropName(String text) {
    final patterns = <RegExp>[
      RegExp(
        r'\b(?:add|create|new|record|register)\s+(?:a\s+|an\s+|new\s+)?crop\s+(?:of\s+|named\s+|called\s+)?([A-Za-z][A-Za-z ]{1,40})',
        caseSensitive: false,
      ),
      RegExp(
        r'\b(?:add|create|sow|sowed|sown|plant|planted|record|register)\s+(?:a\s+|an\s+|new\s+)?([A-Za-z][A-Za-z ]{1,40}?)\s+crop\b',
        caseSensitive: false,
      ),
      RegExp(
        r'\b(?:add|sow|sowed|sown|plant|planted)\s+(?:a\s+|an\s+|new\s+)?(wheat|rice|paddy|maize|corn|cotton|soybean|soya|sugarcane|potato|tomato|onion|gram|chickpea|lentil|mustard|groundnut|peanut|bajra|jowar|barley|millet|banana|mango|grapes|turmeric|chilli|chili|okra|brinjal|cabbage|cauliflower|beans|pea|peas|sesame|castor|sunflower|jute|tea|coffee|rubber|ginger)\b',
        caseSensitive: false,
      ),
    ];
    for (final pattern in patterns) {
      final match = pattern.firstMatch(text);
      if (match == null) continue;
      var raw = match.group(1) ?? '';
      raw = raw.replaceFirst(
        RegExp(
          r'\s+(?:in|to|on|for|at|today|now|tomorrow|please)$',
          caseSensitive: false,
        ),
        '',
      );
      final cleaned = _cleanVoiceCropName(raw);
      if (cleaned.isNotEmpty) return cleaned;
    }
    return null;
  }

  Future<void> _saveVoiceCrop(
    String crop,
    AppState appState,
    LanguageOption language,
  ) async {
    final title = _cleanVoiceCropName(crop);
    if (title.isEmpty) {
      await _speakEnglish(
        'Please tell me the crop name. For example wheat, rice or potato.',
        language,
      );
      return;
    }
    final plotName = '$title plot';
    final today = DateTime.now().toIso8601String().split('T').first;
    try {
      await appState.addField(
        CropField(
          id: '',
          name: plotName,
          fieldNumber: appState.fields.length + 1,
          userName: appState.currentProfile?.name,
          crop: title,
          area: 0.404686,
          areaUnit: 'hectares',
          sowingDate: today,
          cropStage: 'Germination',
          healthScore: 72,
          prevHealthScore: 70,
          lastScanDate: today,
          moistureStatus: 'NORMAL',
          zones: const [],
          sensors: const [],
          activeAlerts: const [],
          location: null,
        ),
      );
      _addCropStep = 'idle';
      await _speakEnglish('$title crop added to $plotName.', language);
    } catch (e) {
      await _speakEnglish(
        'I could not save $title crop. ${e.toString().replaceFirst("Exception: ", "")}',
        language,
      );
    }
  }

  Future<bool> _handleLocalCropVoice(
    String spokenText,
    AppState appState,
    LanguageOption language,
  ) async {
    final lower = spokenText.toLowerCase().trim();
    if (_addCropStep == 'ask_crop') {
      if (lower == 'cancel' || lower == 'stop' || lower == 'no') {
        _addCropStep = 'idle';
        await _speakEnglish('Crop adding cancelled.', language);
        return true;
      }
      final crop = _cleanVoiceCropName(spokenText);
      if (crop.isEmpty) {
        await _speakEnglish(
          'Please tell me the crop name. For example wheat, rice or potato.',
          language,
        );
        return true;
      }
      await _saveVoiceCrop(crop, appState, language);
      return true;
    }
    if (!_isCropPhrase(spokenText)) return false;
    final extracted = _extractVoiceCropName(spokenText);
    if (extracted != null) {
      await _saveVoiceCrop(extracted, appState, language);
      return true;
    }
    _addCropStep = 'ask_crop';
    await _speakEnglish(
      'Which crop do you want to add? For example wheat, rice, potato or tomato.',
      language,
    );
    return true;
  }

  Future<Map<String, dynamic>?> _requestAgentReply(
    String spokenText,
    LanguageOption language,
  ) async {
    // Send the farmer's original words. The backend Gemini flow understands
    // native scripts and mixed Hindi/English better than a lossy pre-translation.
    final data = await ApiService.agentMessage(
      message: spokenText,
      context: _agentContext,
      language: language.code,
      sessionId: _agentSessionId,
    );

    final intent = (data['intent'] ?? '').toString();
    if (intent == 'UNKNOWN') {
      final lower = spokenText.toLowerCase();
      final isBookingRequest =
          lower.contains('book') ||
          lower.contains('drone') ||
          lower.contains('scan') ||
          lower.contains('booking');
      final hasGeminiAnswer =
          data['source'] == 'gemini' &&
          (data['reply'] ?? '').toString().trim().isNotEmpty;
      // Keep the local booking/help flow for booking words. For other general
      // questions, use Gemini's reply directly so it is not requested twice.
      if (isBookingRequest || !hasGeminiAnswer) return null;
      final ctx = data['context'];
      _agentContext = ctx is Map ? Map<String, dynamic>.from(ctx) : null;
      return data;
    }

    final ctx = data['context'];
    _agentContext = ctx is Map ? Map<String, dynamic>.from(ctx) : null;
    return data;
  }

  Future<void> _handleAgentResponse(
    Map<String, dynamic> data,
    LanguageOption language,
    AppState appState, {
    String originalMessage = '',
  }) async {
    final intent = (data['intent'] ?? '').toString();
    final rawReply = (data['reply'] ?? data['reply_text'] ?? '')
        .toString()
        .trim();
    final commands = _extractAgentCommands(data);
    final requiresConfirmation = data['requires_confirmation'] == true;
    final confirmation = data['confirmation'];

    // Auto-execute explicit create commands so the farmer doesn't have to
    // repeat "yes" after already giving the full instruction by voice.
    if (requiresConfirmation &&
        confirmation is Map &&
        _shouldAutoExecute(originalMessage, intent, confirmation)) {
      final action = (confirmation['action'] ?? '').toString();
      final payloadRaw = confirmation['payload'];
      if (action.isNotEmpty && payloadRaw is Map) {
        try {
          final res = await ApiService.agentExecute(
            action: action,
            payload: Map<String, dynamic>.from(payloadRaw),
            confirmed: true,
            sessionId: _agentSessionId,
          );
          final execData = ApiService.asMap(res['data']);
          _agentContext = null;
          await _refreshAgentData(appState);
          final msg = (execData['message'] ?? res['message'] ?? rawReply)
              .toString();
          final moved = await _navigateFromAgent(
            _extractAgentCommands(execData.isNotEmpty ? execData : data),
          );
          if (moved) return;
          await _speakEnglish(msg.isEmpty ? 'Saved.' : msg, language);
          return;
        } catch (e) {
          await _speakEnglish(
            'I could not save that. ${e.toString().replaceFirst("Exception: ", "")}',
            language,
          );
          return;
        }
      }
    }

    final reply = rawReply.isEmpty ? 'Done.' : rawReply;
    final hasResult = data['result'] != null;
    final writeIntents = {'CREATE_FIELD', 'CREATE_CROP', 'UPDATE_CROP'};
    final completedWrite =
        hasResult || (writeIntents.contains(intent) && !requiresConfirmation);

    if (completedWrite) {
      await _refreshAgentData(appState);
    }

    if (intent == 'NAVIGATE_TO_SCREEN' && !requiresConfirmation) {
      final moved = await _navigateFromAgent(commands);
      if (moved) return;
    }

    final replyLanguage = (data['reply_language'] ?? '').toString().trim();
    if (replyLanguage.isNotEmpty && data['source'] == 'gemini') {
      // Gemini already replied in the farmer's language; do not translate it
      // again (that used to mangle native-language answers).
      await _playSpeech(reply, language.code);
    } else {
      await _speakEnglish(reply, language);
    }
  }

  bool _shouldAutoExecute(
    String originalMessage,
    String intent,
    Map confirmation,
  ) {
    final action = (confirmation['action'] ?? '').toString();
    if (action != 'create_field' && action != 'create_crop') return false;
    final lower = originalMessage.toLowerCase();
    const triggers = [
      'add',
      'create',
      'new',
      'register',
      'make',
      'banao',
      'bana',
      'jodo',
      'जोड़',
      'बना',
      'बनाओ',
      'नया',
      'नई',
      'शेत',
      'खेत',
      'plot',
      'field',
      'crop',
      'fasal',
      'फसल',
      'पीक',
    ];
    return triggers.any((t) => lower.contains(t));
  }

  List<Map<String, dynamic>> _extractAgentCommands(Map<String, dynamic> data) {
    final commands = <Map<String, dynamic>>[];
    final list = data['ui_commands'];
    if (list is List) {
      for (final item in list) {
        if (item is Map) commands.add(Map<String, dynamic>.from(item));
      }
    }
    final single = data['ui_command'];
    if (single is Map && commands.isEmpty) {
      commands.add(Map<String, dynamic>.from(single));
    }
    return commands;
  }

  Future<void> _refreshAgentData(AppState appState) async {
    try {
      await Future.wait([
        appState.refreshFields(silent: true),
        appState.refreshCrops(silent: true),
        appState.refreshSuggestions(silent: true),
      ]);
    } catch (_) {}
  }

  bool _isStopVoiceCommand(String s) {
    return s == 'stop' ||
        s == 'pause' ||
        s == 'stop listening' ||
        s == 'pause listening' ||
        s.contains('band karo') ||
        s.contains('ruk ja') ||
        s.contains('ruko') ||
        s.contains('थांब') ||
        s.contains('रोको');
  }

  bool _isCloseVoiceCommand(String s) {
    return s == 'close' ||
        s == 'go back' ||
        s == 'back' ||
        s.contains('close assistant') ||
        s.contains('close chat') ||
        s.contains('बंद करो') ||
        s.contains('बंद कर');
  }

  _LocalNav? _detectLocalNavigation(String text) {
    final s = text.toLowerCase().trim();
    bool hasAny(List<String> words) => words.any((w) => s.contains(w));
    final isNav = hasAny([
      'open',
      'go to',
      'show',
      'take me',
      'navigate',
      'खोल',
      'दिखा',
      'जा',
      'खुले',
    ]);
    final direct = hasAny([
      'home',
      'dashboard',
      'profile',
      'my fields',
      'crop health',
      'my crop',
      'water map',
    ]);
    if (!isNav && !direct) return null;
    if (hasAny([
      'crop health',
      'my crop',
      'crop',
      'suggestion',
      'water map',
      'health map',
      'फसल',
      'पीक',
    ])) {
      if (hasAny([
        'add',
        'create',
        'new',
        'register',
        'जोड़',
        'बना',
        'नया',
        'लगा',
        'बो',
      ]))
        return null;
      return const _LocalNav(2, 'Crop Health');
    }
    if (hasAny(['my field', 'fields', 'field', 'खेत', 'शेत'])) {
      // avoid catching "add field" as navigation
      if (hasAny(['add', 'create', 'new', 'register', 'जोड़', 'बना', 'नया']))
        return null;
      return const _LocalNav(1, 'Add Crop');
    }
    if (hasAny(['profile', 'account', 'setting', 'प्रोफाइल'])) {
      return const _LocalNav(3, 'Profile');
    }
    if (hasAny(['home', 'dashboard', 'होम'])) {
      return const _LocalNav(0, 'Home');
    }
    return null;
  }

  String _highlightTargetForTab(int tab) {
    switch (tab) {
      case 0:
        return 'dashboard_booking';
      case 1:
        return 'add_crop_form';
      case 2:
        return 'crop_health_map';
      case 3:
        return 'profile';
      default:
        return 'home';
    }
  }

  String _labelForTab(int tab) {
    switch (tab) {
      case 0:
        return 'Home';
      case 1:
        return 'Add Crop';
      case 2:
        return 'Crop Health';
      case 3:
        return 'Profile';
      default:
        return 'Home';
    }
  }

  Future<void> _navigateToTab(int tab, {String? message}) async {
    debugPrint('[NAV] Command recognized -> tab=$tab (${_labelForTab(tab)})');
    _speechRequestId++;
    await _audioPlayer.stop();
    if (!mounted) return;
    AppShellController.requestPostNavExplain(tab, message: message);
    AppShellController.showAiOverlay(
      message: message ?? 'Showing ${_labelForTab(tab)}',
      target: _highlightTargetForTab(tab),
    );
    await _handleClose();
    AppShellController.tabIndex.value = tab;
  }

  Future<bool> _navigateFromAgent(List<Map<String, dynamic>> commands) async {
    for (final command in commands) {
      if ((command['type'] ?? '').toString() != 'navigate') continue;
      final route = (command['route'] ?? '').toString();
      final tab = AppShellController.tabForRoute(route);
      if (tab == null) continue;
      debugPrint('[NAV] Command recognized (agent) -> route=$route tab=$tab');
      _speechRequestId++;
      await _audioPlayer.stop();
      AppShellController.requestPostNavExplain(tab);
      AppShellController.showAiOverlay(
        message: 'Showing ${_labelForTab(tab)}',
        target: _highlightTargetForTab(tab),
      );
      await _handleClose();
      AppShellController.tabIndex.value = tab;
      return true;
    }
    return false;
  }

  Future<String> _translateReply(String text, String languageCode) async {
    final code = languageCode.trim().toLowerCase();
    if (code == 'en' || code.startsWith('en-')) return text;
    try {
      final translated = await _sarvamService.translateText(
        text: text,
        sourceLang: 'en',
        targetLang: languageCode,
      );
      if (translated.trim().isNotEmpty) return translated;
    } catch (_) {}
    return text;
  }

  Future<void> _speakEnglish(
    String replyEnglish,
    LanguageOption language,
  ) async {
    final localized = await _translateReply(replyEnglish, language.code);
    await _playSpeech(localized, language.code);
  }

  Future<void> _handleLegacyLocalInput(
    String spokenText,
    AppState appState,
    LanguageOption language,
  ) async {
    final lower = spokenText.toLowerCase();
    String replyEnglish = '';

    if (_addCropStep == 'idle' &&
        _addFieldStep == 'idle' &&
        _bookingStep == 'idle' &&
        (lower.contains('add crop') ||
            lower.contains('add a crop') ||
            lower.contains('new crop') ||
            lower.contains('create crop') ||
            lower.contains('crop add') ||
            lower.contains('register crop'))) {
      _addCropStep = 'ask_crop';
      replyEnglish = 'Which crop do you want to add? For example wheat, rice, potato or tomato.';
    } else if (_addCropStep == 'ask_crop') {
      _newCropName = _cleanVoiceCropName(spokenText);
      _newCropPlotName = _newCropName.isEmpty
          ? 'Crop plot'
          : '$_newCropName plot';
      final newField = CropField(
        id: '',
        name: _newCropPlotName,
        fieldNumber: appState.fields.length + 1,
        userName: appState.currentProfile?.name,
        crop: _newCropName,
        area: 0.404686,
        areaUnit: 'hectares',
        sowingDate: DateTime.now().toIso8601String().split('T').first,
        cropStage: 'Germination',
        healthScore: 72,
        prevHealthScore: 70,
        lastScanDate: DateTime.now().toIso8601String().split('T').first,
        moistureStatus: 'NORMAL',
        zones: const [],
        sensors: const [],
        activeAlerts: const [],
        location: null,
      );
      await appState.addField(newField);
      replyEnglish =
          'Crop $_newCropName has been added to $_newCropPlotName successfully!';
      _addCropStep = 'idle';
    } else if (_addFieldStep == 'idle' &&
        _bookingStep == 'idle' &&
        (lower.contains('add field') ||
            lower.contains('add a field') ||
            lower.contains('new field') ||
            lower.contains('field add') ||
            lower.contains('create field') ||
            lower.contains('register field') ||
            lower.contains('खेत जोड़') ||
            lower.contains('नया खेत') ||
            lower.contains('खेत बना'))) {
      _addFieldStep = 'ask_name';
      replyEnglish = 'Sure! What name would you like to give your new field?';
    } else if (_addFieldStep == 'ask_name') {
      _newFieldName = spokenText;
      _addFieldStep = 'ask_crop';
      replyEnglish = 'Which crop is planted in $_newFieldName?';
    } else if (_addFieldStep == 'ask_crop') {
      _newFieldCrop = spokenText;
      _addFieldStep = 'ask_area';
      replyEnglish = 'What is the area of $_newFieldName in acres?';
    } else if (_addFieldStep == 'ask_area') {
      final numMatch = RegExp(r'(\d+(?:\.\d+)?)').firstMatch(spokenText);
      _newFieldArea = numMatch != null
          ? (double.tryParse(numMatch.group(1)!) ?? 2.0)
          : 2.0;
      _addFieldStep = 'ask_location';
      replyEnglish = 'What is the location or village name for $_newFieldName?';
    } else if (_addFieldStep == 'ask_location') {
      _newFieldLocation = spokenText;
      _addFieldStep = 'confirm';
      replyEnglish =
          'Please confirm adding this field: Name $_newFieldName, Crop $_newFieldCrop, Area $_newFieldArea acres, Location $_newFieldLocation. Say yes or confirm to save.';
    } else if (_addFieldStep == 'confirm') {
      if (lower.contains('yes') ||
          lower.contains('confirm') ||
          lower.contains('ok') ||
          lower.contains('haan') ||
          lower.contains('हां') ||
          lower.contains('होय') ||
          lower.contains('ठीक')) {
        final newField = CropField(
          id: 'field_${DateTime.now().millisecondsSinceEpoch}',
          name: _newFieldName,
          fieldNumber: appState.fields.length + 1,
          userName: appState.currentProfile?.name,
          crop: _newFieldCrop,
          area: _newFieldArea,
          areaUnit: 'acres',
          sowingDate: DateTime.now().toIso8601String().split('T').first,
          cropStage: 'Vegetative',
          healthScore: 85,
          prevHealthScore: 82,
          lastScanDate: DateTime.now().toIso8601String().split('T').first,
          moistureStatus: 'Optimal',
          zones: const [],
          sensors: const [],
          activeAlerts: const [],
          location: _newFieldLocation,
        );
        await appState.addField(newField);
        replyEnglish =
            'Field $_newFieldName has been added to My Fields successfully!';
      } else {
        replyEnglish = 'Adding field cancelled.';
      }
      _addFieldStep = 'idle';
    } else if (_bookingStep == 'idle' &&
        (lower.contains('drone') ||
            lower.contains('ड्रोन') ||
            lower.contains('book') ||
            lower.contains('बुक'))) {
      _bookingStep = 'ask_field';
      final fieldNames = appState.fields.map((f) => f.name).join(', ');
      replyEnglish = fieldNames.isNotEmpty
          ? 'Which field would you like to book the drone for? Your fields are: $fieldNames.'
          : 'Which field would you like to book the drone for?';
    } else if (_bookingStep == 'ask_field') {
      final matchedField = _matchField(spokenText, appState.fields);
      if (matchedField != null) {
        _bookingFieldId = matchedField.id;
        _bookingFieldName = matchedField.name;
        _bookingStep = 'ask_date';
        replyEnglish =
            'Got it, $_bookingFieldName. What date would you like to schedule the drone for?';
      } else if (appState.fields.isEmpty) {
        _bookingFieldId = 'voice_field';
        _bookingFieldName = spokenText;
        _bookingStep = 'ask_date';
        replyEnglish =
            'Got it, $_bookingFieldName. What date would you like to schedule the drone for?';
      } else {
        final fieldNames = appState.fields.map((f) => f.name).join(', ');
        replyEnglish =
            'I could not match that field. Please say the exact field name from: $fieldNames.';
      }
    } else if (_bookingStep == 'ask_date') {
      _bookingDate = spokenText;
      _bookingStep = 'ask_time';
      replyEnglish =
          'What time would you like for $_bookingDate? For example, morning or afternoon.';
    } else if (_bookingStep == 'ask_time') {
      _bookingTime = spokenText;
      _bookingStep = 'confirm';
      replyEnglish =
          'Please confirm your drone booking: Field ${_bookingFieldName.isNotEmpty ? _bookingFieldName : 'selected field'}, Date $_bookingDate, Time $_bookingTime. Say yes or confirm to complete.';
    } else if (_bookingStep == 'confirm') {
      if (lower.contains('yes') ||
          lower.contains('confirm') ||
          lower.contains('ok') ||
          lower.contains('haan') ||
          lower.contains('हां') ||
          lower.contains('होय') ||
          lower.contains('ठीक')) {
        final fieldName = _bookingFieldName.isNotEmpty
            ? _bookingFieldName
            : 'your field';
        final now = DateTime.now();
        final bookingDt =
            lower.contains('tomorrow') ||
                _bookingDate.toLowerCase().contains('tomorrow') ||
                _bookingDate.contains('कल')
            ? now.add(const Duration(days: 1))
            : now;
        await appState.requestDroneScan(
          fieldId: _bookingFieldId.isNotEmpty
              ? _bookingFieldId
              : (appState.fields.isNotEmpty ? appState.fields.first.id : '1'),
          scanType: 'Multispectral Crop Health',
          date: _bookingDate,
          time: _bookingTime,
          bookingDatetime: bookingDt,
        );
        replyEnglish =
            'Your drone booking is confirmed for $fieldName on $_bookingDate at $_bookingTime and added to your Booking History.';
      } else {
        replyEnglish =
            'Drone booking cancelled. Let me know if you want to book again.';
      }
      _bookingStep = 'idle';
    } else if (lower.contains('soil health') ||
        lower.contains('soil card') ||
        lower.contains('soil report') ||
        lower.contains('मिट्टी') ||
        lower.contains('मृदा')) {
      final targetField =
          _matchField(spokenText, appState.fields) ??
          (appState.fields.isNotEmpty ? appState.fields.first : null);
      final cards = targetField != null
          ? appState.getCardsForField(targetField.id)
          : appState.soilHealthCards.values.expand((c) => c).toList();
      if (cards.isEmpty) {
        replyEnglish =
            'No Soil Health Card is uploaded yet${targetField != null ? ' for ${targetField.name}' : ''}. Open Soil Health Card in the app to scan or upload one.';
      } else {
        final c = cards.first;
        final nutrientSummary = c.nutrients
            .take(4)
            .map((n) => '${n.name}: ${n.value} ${n.unit}')
            .join(', ');
        final rec = c.fertilizerRecommendations.isNotEmpty
            ? 'Recommendation: ${c.fertilizerRecommendations.first}'
            : '';
        replyEnglish =
            'Latest Soil Health Card for ${targetField?.name ?? 'your field'}: ${nutrientSummary.isNotEmpty ? nutrientSummary : 'Soil type ${c.soilType ?? 'recorded'}'}. $rec';
      }
    } else if (lower.contains('store') ||
        lower.contains('shop') ||
        lower.contains('fertilizer') ||
        lower.contains('seed') ||
        lower.contains('दुकान') ||
        lower.contains('स्टोर') ||
        lower.contains('खाद') ||
        lower.contains('बीज')) {
      replyEnglish = 'Nearby agricultural stores on the Stores map: 1. Agri Input Store for Seeds and Fertilizer. 2. Farm Supply Center for Tools and Irrigation. 3. Village Krushi Seva Kendra for Crop protection and Seeds.';
    } else if (lower.contains('report') ||
        lower.contains('wrong') ||
        lower.contains('problem') ||
        lower.contains('issue') ||
        lower.contains('suggestion') ||
        lower.contains('advice') ||
        lower.contains('समस्या') ||
        lower.contains('रिपोर्ट') ||
        lower.contains('सुझाव')) {
      final targetField =
          _matchField(spokenText, appState.fields) ??
          (appState.fields.isNotEmpty ? appState.fields.first : null);
      if (targetField == null) {
        replyEnglish = 'You do not have any fields added yet. Say "add field" to register your first field.';
      } else {
        final problemZones = targetField.zones
            .where((z) => z.risk.toLowerCase() != 'none')
            .map((z) => '${z.name}: ${z.status}')
            .join('; ');
        final alerts = targetField.activeAlerts.join(', ');
        replyEnglish =
            'Report for ${targetField.name} (${targetField.crop}): Health score is ${targetField.healthScore.toStringAsFixed(0)} percent, moisture is ${targetField.moistureStatus}. ${problemZones.isNotEmpty ? 'Issues found in $problemZones. ' : 'No major zone issues detected. '}${alerts.isNotEmpty ? 'Alerts: $alerts. ' : ''}Suggestion: Monitor irrigation and book a multispectral drone scan if stress increases.';
      }
    } else {
      // Prefer Gemini (read-only endpoint) because it understands natural
      // language, native scripts and mixed Hindi/English far better.
      final aiReply = await _sarvamService.askGemini(
        query: spokenText,
        languageCode: language.code,
        profile: appState.currentProfile,
        fields: appState.fields,
      );
      if (aiReply != null && aiReply.trim().isNotEmpty) {
        await _playSpeech(aiReply.trim(), language.code);
        return;
      }
      final response = await _sarvamService.generateFarmerResponse(
        query: spokenText,
        languageCode: language.code,
        profile: appState.currentProfile,
        fields: appState.fields,
      );
      await _playSpeech(response, language.code);
      return;
    }

    await _speakEnglish(replyEnglish, language);
  }

  Widget _buildQuickActions() {
    if (!_showQuickActions) return const SizedBox.shrink();
    final items = const [
      ('Crop Health', 'open crop health', Icons.spa_rounded),
      ('Add Crop', 'add crop', Icons.add_circle_outline_rounded),
      ('Book Drone', 'book drone', Icons.flight_takeoff_rounded),
      ('Profile', 'open profile', Icons.person_outline_rounded),
    ];
    return Wrap(
      alignment: WrapAlignment.center,
      spacing: 10,
      runSpacing: 10,
      children: [
        for (final item in items)
          _glassQuickAction(
            icon: item.$3,
            label: item.$1,
            onTap: () async {
              // Hide the options as soon as one is chosen. They come back only
              // when the farmer starts a fresh prompt (mic tap).
              setState(() => _showQuickActions = false);
              HapticFeedback.selectionClick();
              await _cancelListeningSilently();
              await _handleUserVoiceInput(item.$2);
            },
          ),
      ],
    );
  }

  Widget _glassQuickAction({
    required IconData icon,
    required String label,
    required VoidCallback onTap,
  }) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(22),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            onTap: onTap,
            borderRadius: BorderRadius.circular(22),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(22),
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [
                    const Color(0xFF3B82F6).withValues(alpha: 0.42),
                    const Color(0xFF1E3A8A).withValues(alpha: 0.55),
                  ],
                ),
                border: Border.all(
                  color: Colors.white.withValues(alpha: 0.62),
                  width: 1.2,
                ),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFF60A5FA).withValues(alpha: 0.24),
                    blurRadius: 16,
                    offset: const Offset(0, 5),
                  ),
                ],
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(icon, color: const Color(0xFFBFDBFE), size: 17),
                  const SizedBox(width: 7),
                  Text(
                    label,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      letterSpacing: 0.15,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  CropField? _matchField(String spokenText, List<CropField> fields) {
    if (fields.isEmpty) return null;
    final lower = spokenText.toLowerCase().trim();

    // 1. Exact full field-name match (longest name first)
    final sorted = [...fields]
      ..sort((a, b) => b.name.length.compareTo(a.name.length));
    for (final f in sorted) {
      if (lower.contains(f.name.toLowerCase())) {
        return f;
      }
    }

    // 2. Word-boundary match for field suffix/identifier (e.g. "a", "b", "1", "2")
    for (final f in sorted) {
      final tokens = f.name
          .toLowerCase()
          .split(RegExp(r'\s+'))
          .where((t) => t.isNotEmpty && t != 'field' && t != 'feild')
          .toList();
      for (final token in tokens) {
        final pattern = RegExp(
          r'(?:^|\s)' + RegExp.escape(token) + r'(?:$|\s)',
        );
        if (pattern.hasMatch(lower)) {
          return f;
        }
      }
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final activeLangObj = _languages.firstWhere(
      (l) => l.name == _selectedLanguage,
      orElse: () => _languages.first,
    );

    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) {
          if (_isSelectingLanguage) {
            setState(() => _isSelectingLanguage = false);
          } else {
            _handleClose();
          }
        }
      },
      child: Scaffold(
        backgroundColor: _bgDeepDark,
        body: Stack(
          children: [
            // 1. Deep dark radial base gradient
            Positioned.fill(
              child: DecoratedBox(
                decoration: BoxDecoration(
                  gradient: RadialGradient(
                    center: const Alignment(0.0, -0.25),
                    radius: 1.25,
                    colors: [_bgMidDark, _bgDeepDark, const Color(0xFF020814)],
                    stops: const [0.0, 0.58, 1.0],
                  ),
                ),
              ),
            ),

            // 2. Smooth Gemini-style bottom blue radial glow
            Positioned.fill(
              child: AnimatedBuilder(
                animation: _glowController,
                builder: (context, _) {
                  final angle = _glowController.value * 2 * math.pi;
                  final driftX1 = math.sin(angle) * 0.55;
                  final driftX2 = math.cos(angle * 0.8) * 0.50;
                  final pulse = 0.5 + 0.5 * math.sin(angle * 3);

                  final baseOpacity = !_isSpeakerOn
                      ? 0.10
                      : _isAiSpeaking
                      ? (0.50 + 0.14 * pulse)
                      : (0.35 + 0.08 * pulse);

                  return IgnorePointer(
                    child: Stack(
                      children: [
                        // Primary drifting bottom light lobe
                        Align(
                          alignment: Alignment.bottomCenter,
                          child: Container(
                            height: MediaQuery.of(context).size.height * 0.52,
                            decoration: BoxDecoration(
                              gradient: RadialGradient(
                                center: Alignment(driftX1, 1.18),
                                radius: 1.15 + 0.10 * pulse,
                                colors: [
                                  _glowGreenLight.withValues(
                                    alpha: baseOpacity,
                                  ),
                                  _glowGreenMid.withValues(
                                    alpha: baseOpacity * 0.55,
                                  ),
                                  Colors.transparent,
                                ],
                                stops: const [0.0, 0.48, 1.0],
                              ),
                            ),
                          ),
                        ),
                        // Secondary counter-drifting light-blue lobe
                        Align(
                          alignment: Alignment.bottomCenter,
                          child: Container(
                            height: MediaQuery.of(context).size.height * 0.42,
                            decoration: BoxDecoration(
                              gradient: RadialGradient(
                                center: Alignment(driftX2, 1.22),
                                radius: 0.95,
                                colors: [
                                  const Color(0xFF93C5FD)
                                      .withValues(alpha: baseOpacity * 0.75),
                                  _glowGreenLight.withValues(
                                    alpha: baseOpacity * 0.35,
                                  ),
                                  Colors.transparent,
                                ],
                                stops: const [0.0, 0.45, 1.0],
                              ),
                            ),
                          ),
                        ),
                        // Soft bottom-edge linear mist
                        Align(
                          alignment: Alignment.bottomCenter,
                          child: Container(
                            height: 110,
                            decoration: BoxDecoration(
                              gradient: LinearGradient(
                                begin: Alignment.bottomCenter,
                                end: Alignment.topCenter,
                                colors: [
                                  _glowGreenLight.withValues(
                                    alpha: baseOpacity * 0.65,
                                  ),
                                  Colors.transparent,
                                ],
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  );
                },
              ),
            ),

            // 3. Minimal Foreground Voice UI
            SafeArea(
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 20,
                  vertical: 12,
                ),
                child: Column(
                  children: [
                    // TOP BAR: Language trigger (left) & Close X (right)
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        _buildLanguageTrigger(activeLangObj),
                        _buildCloseButton(),
                      ],
                    ),

                    // CENTER STAGE: Voice transcript or inline game-style language wheel
                    Expanded(
                      child: Center(
                        child: AnimatedSwitcher(
                          duration: const Duration(milliseconds: 340),
                          switchInCurve: Curves.easeOutCubic,
                          switchOutCurve: Curves.easeInCubic,
                          transitionBuilder: (child, animation) {
                            return FadeTransition(
                              opacity: animation,
                              child: ScaleTransition(
                                scale: Tween<double>(
                                  begin: 0.92,
                                  end: 1.0,
                                ).animate(animation),
                                child: child,
                              ),
                            );
                          },
                          child: _isSelectingLanguage
                              ? _buildInlineLanguageWheel(appState)
                              : Padding(
                                  key: const ValueKey('voice_transcript'),
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 14,
                                  ),
                                  child: Column(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      ConstrainedBox(
                                        constraints: BoxConstraints(
                                          maxHeight:
                                              MediaQuery.of(context).size.height *
                                              0.42,
                                        ),
                                        child: SingleChildScrollView(
                                          reverse: true,
                                          physics:
                                              const BouncingScrollPhysics(),
                                          child: _buildWordByWordText(),
                                        ),
                                      ),
                                      const SizedBox(height: 18),
                                      _buildQuickActions(),
                                    ],
                                  ),
                                ),
                        ),
                      ),
                    ),

                    if (_showTextChat) _buildTextChatInput(),
                    const SizedBox(height: 10),
                    // BOTTOM 4-BUTTON DOCK
                    Padding(
                      padding: const EdgeInsets.only(bottom: 20),
                      child: FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          crossAxisAlignment: CrossAxisAlignment.center,
                          children: [
                            _buildSideControlButton(
                              icon: _isSpeakerOn
                                  ? Icons.volume_up_rounded
                                  : Icons.volume_off_rounded,
                              isActive: _isSpeakerOn,
                              activeColor: _glowGreenLight,
                              onTap: _toggleSpeaker,
                            ),
                            const SizedBox(width: 14),
                            _buildSideControlButton(
                              icon: _showTextChat
                                  ? Icons.keyboard_hide_rounded
                                  : Icons.chat_bubble_outline_rounded,
                              isActive: _showTextChat,
                              activeColor: _glowGreenLight,
                              onTap: () {
                                HapticFeedback.selectionClick();
                                setState(() => _showTextChat = !_showTextChat);
                              },
                            ),
                            const SizedBox(width: 14),
                            _buildCenterVoiceButton(),
                            const SizedBox(width: 14),
                            _buildSideControlButton(
                              icon: _handsFree
                                  ? Icons.graphic_eq_rounded
                                  : Icons.mic_off_rounded,
                              isActive: _handsFree,
                              activeColor: _glowGreenLight,
                              onTap: _toggleHandsFree,
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildInlineLanguageWheel(AppState appState) {
    return Column(
      key: const ValueKey('inline_language_wheel'),
      mainAxisSize: MainAxisSize.min,
      children: [
        SizedBox(
          height: 240,
          width: 280,
          child: Stack(
            alignment: Alignment.center,
            children: [
              Container(
                height: 54,
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.centerLeft,
                    end: Alignment.centerRight,
                    colors: [
                      Colors.transparent,
                      _glowGreenLight.withValues(alpha: 0.14),
                      Colors.transparent,
                    ],
                  ),
                  border: Border.symmetric(
                    horizontal: BorderSide(
                      color: _glowGreenLight.withValues(alpha: 0.65),
                      width: 1.3,
                    ),
                  ),
                ),
              ),
              ListWheelScrollView.useDelegate(
                controller: _wheelController,
                itemExtent: 54,
                perspective: 0.005,
                diameterRatio: 1.4,
                physics: const FixedExtentScrollPhysics(),
                onSelectedItemChanged: (idx) {
                  HapticFeedback.selectionClick();
                  setState(() {
                    _focusedLanguageIndex = idx;
                  });
                },
                childDelegate: ListWheelChildBuilderDelegate(
                  childCount: _languages.length,
                  builder: (context, index) {
                    final item = _languages[index];
                    final isSelected = index == _focusedLanguageIndex;
                    final distance = (index - _focusedLanguageIndex).abs();
                    final opacity = (1.0 - (distance * 0.30)).clamp(0.20, 1.0);

                    return GestureDetector(
                      behavior: HitTestBehavior.opaque,
                      onTap: () {
                        _wheelController.animateToItem(
                          index,
                          duration: const Duration(milliseconds: 260),
                          curve: Curves.easeOutCubic,
                        );
                      },
                      child: AnimatedOpacity(
                        duration: const Duration(milliseconds: 160),
                        opacity: opacity,
                        child: Center(
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Text(
                                item.nativeName,
                                style: TextStyle(
                                  color: isSelected
                                      ? Colors.white
                                      : Colors.white60,
                                  fontSize: isSelected ? 22 : 16.5,
                                  fontWeight: isSelected
                                      ? FontWeight.w700
                                      : FontWeight.w500,
                                  letterSpacing: 0.2,
                                ),
                              ),
                              if (item.nativeName != item.name) ...[
                                const SizedBox(width: 8),
                                Text(
                                  item.name,
                                  style: TextStyle(
                                    color: isSelected
                                        ? const Color(0xFF93C5FD)
                                        : Colors.white30,
                                    fontSize: 13,
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                              ],
                            ],
                          ),
                        ),
                      ),
                    );
                  },
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 20),
        GestureDetector(
          onTap: () => _confirmLanguageSelection(appState),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 34, vertical: 12),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(30),
              gradient: const LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [Color(0xFF60A5FA), Color(0xFF2563EB)],
              ),
              border: Border.all(
                color: Colors.white.withValues(alpha: 0.55),
                width: 1.2,
              ),
              boxShadow: [
                BoxShadow(
                  color: _glowGreenLight.withValues(alpha: 0.35),
                  blurRadius: 16,
                  offset: const Offset(0, 4),
                ),
              ],
            ),
            child: const Text(
              'Select',
              style: TextStyle(
                color: _bgDeepDark,
                fontSize: 15,
                fontWeight: FontWeight.w800,
                letterSpacing: 0.4,
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildLanguageTrigger(LanguageOption activeLang) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(30),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
        child: Material(
          color: _isSelectingLanguage
              ? _glowGreenLight.withValues(alpha: 0.18)
              : Colors.white.withValues(alpha: 0.07),
          child: InkWell(
            onTap: _toggleInlineLanguagePicker,
            borderRadius: BorderRadius.circular(30),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(30),
                border: Border.all(
                  color: _isSelectingLanguage
                      ? _glowGreenLight.withValues(alpha: 0.65)
                      : Colors.white.withValues(alpha: 0.14),
                ),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(
                    Icons.translate_rounded,
                    color: _glowGreenLight,
                    size: 16,
                  ),
                  const SizedBox(width: 7),
                  Text(
                    activeLang.nativeName,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 13.5,
                      fontWeight: FontWeight.w600,
                      letterSpacing: 0.2,
                    ),
                  ),
                  const SizedBox(width: 4),
                  AnimatedRotation(
                    turns: _isSelectingLanguage ? 0.5 : 0.0,
                    duration: const Duration(milliseconds: 240),
                    child: const Icon(
                      Icons.keyboard_arrow_down_rounded,
                      color: Colors.white70,
                      size: 18,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildCloseButton() {
    return ClipOval(
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
        child: Material(
          color: Colors.white.withValues(alpha: 0.07),
          child: InkWell(
            onTap: _handleClose,
            customBorder: const CircleBorder(),
            child: Container(
              width: 42,
              height: 42,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                border: Border.all(color: Colors.white.withValues(alpha: 0.14)),
              ),
              child: const Icon(
                Icons.close_rounded,
                color: Colors.white,
                size: 21,
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildWordByWordText() {
    final visibleWords = _allWords.take(_visibleWordCount).toList();
    if (visibleWords.isEmpty) return const SizedBox.shrink();

    // Group visible words into clean 1-line chunks (~5 words per line).
    // Always show the latest 2 lines clearly, while the older line above fades
    // to low opacity and disappears as new lines arrive.
    const int wordsPerLine = 5;
    final List<List<String>> lines = [];
    for (int i = 0; i < visibleWords.length; i += wordsPerLine) {
      final end = (i + wordsPerLine < visibleWords.length)
          ? i + wordsPerLine
          : visibleWords.length;
      lines.add(visibleWords.sublist(i, end));
    }

    final int startIdx = lines.length > 3 ? lines.length - 3 : 0;
    final visibleLines = lines.sublist(startIdx);

    return ShaderMask(
      shaderCallback: (Rect bounds) {
        return const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [Colors.transparent, Colors.white, Colors.white],
          stops: [0.0, 0.30, 1.0],
        ).createShader(bounds);
      },
      blendMode: BlendMode.dstIn,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          for (int lineIdx = 0; lineIdx < visibleLines.length; lineIdx++)
            Builder(
              builder: (context) {
                final int distFromBottom = visibleLines.length - 1 - lineIdx;
                final double lineOpacity = distFromBottom == 0
                    ? 1.0
                    : distFromBottom == 1
                        ? 0.85
                        : 0.18;
                final double fontSize = distFromBottom <= 1 ? 22 : 18;

                return AnimatedOpacity(
                  key: ValueKey('line_${startIdx + lineIdx}'),
                  duration: const Duration(milliseconds: 280),
                  curve: Curves.easeOutCubic,
                  opacity: lineOpacity,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(vertical: 4),
                    child: Text(
                      visibleLines[lineIdx].join(' '),
                      textAlign: TextAlign.center,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        color: !_isSpeakerOn
                            ? Colors.white.withValues(alpha: 0.65)
                            : Colors.white,
                        fontSize: fontSize,
                        fontWeight: distFromBottom <= 1
                            ? FontWeight.w600
                            : FontWeight.w400,
                        height: 1.35,
                        letterSpacing: -0.3,
                      ),
                    ),
                  ),
                );
              },
            ),
        ],
      ),
    );
  }

  Future<void> _sendTypedMessage() async {
    final text = _chatController.text.trim();
    if (text.isEmpty || _isAgentThinking) return;
    _chatController.clear();
    FocusScope.of(context).unfocus();
    await _cancelListeningSilently();
    setState(() {
      _showQuickActions = false;
      _showTranscriptText(text, animate: true);
    });
    await _handleUserVoiceInput(text);
  }

  Widget _buildTextChatInput() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(4, 0, 4, 8),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(24),
        child: BackdropFilter(
          filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.12),
              borderRadius: BorderRadius.circular(24),
              border: Border.all(color: Colors.white.withValues(alpha: 0.20)),
            ),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _chatController,
                    style: const TextStyle(color: Colors.white, fontSize: 14),
                    textInputAction: TextInputAction.send,
                    onSubmitted: (_) => _sendTypedMessage(),
                    minLines: 1,
                    maxLines: 3,
                    decoration: const InputDecoration(
                      hintText: 'Type your question...',
                      hintStyle: TextStyle(color: Colors.white60),
                      border: InputBorder.none,
                      isDense: true,
                      contentPadding: EdgeInsets.symmetric(
                        horizontal: 10,
                        vertical: 10,
                      ),
                    ),
                  ),
                ),
                IconButton(
                  onPressed: _sendTypedMessage,
                  icon: const Icon(Icons.send_rounded, color: Color(0xFF93C5FD)),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildSideControlButton({
    required IconData icon,
    required bool isActive,
    required Color activeColor,
    required VoidCallback onTap,
  }) {
    return ClipOval(
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 16, sigmaY: 16),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            onTap: onTap,
            customBorder: const CircleBorder(),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 240),
              curve: Curves.easeOutCubic,
              width: 54,
              height: 54,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: isActive
                    ? Colors.white.withValues(alpha: 0.14)
                    : Colors.white.withValues(alpha: 0.06),
                border: Border.all(
                  color: isActive
                      ? activeColor.withValues(alpha: 0.45)
                      : Colors.white.withValues(alpha: 0.14),
                  width: 1.3,
                ),
              ),
              child: Icon(
                icon,
                color: isActive ? Colors.white : Colors.white60,
                size: 23,
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildCenterVoiceButton() {
    return AnimatedBuilder(
      animation: _voiceWaveController,
      builder: (context, _) {
        final wave = _voiceWaveController.value;
        final ringScale = (_isAiSpeaking || _isCallListening)
            ? (1.0 + 0.08 * wave)
            : 1.0;

        return GestureDetector(
          onTap: _onCenterVoiceAction,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Stack(
                alignment: Alignment.center,
                children: [
                  Transform.scale(
                    scale: ringScale,
                    child: Container(
                      width: 84,
                      height: 84,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: (_isAiSpeaking ? Colors.white : _glowGreenLight)
                            .withValues(alpha: _isSpeakerOn ? 0.12 : 0.04),
                      ),
                    ),
                  ),
                  ClipOval(
                    child: BackdropFilter(
                      filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
                      child: AnimatedContainer(
                        duration: const Duration(milliseconds: 260),
                        curve: Curves.easeOutBack,
                        width: 74,
                        height: 74,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          gradient: LinearGradient(
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                            colors: _isAiSpeaking
                                ? [
                                    Colors.white.withValues(alpha: 0.95),
                                    Colors.white.withValues(alpha: 0.82),
                                  ]
                                : [
                                    _glowGreenLight.withValues(alpha: 0.92),
                                    const Color(0xFF2563EB),
                                  ],
                          ),
                          border: Border.all(
                            color: Colors.white.withValues(alpha: 0.65),
                            width: 1.6,
                          ),
                          boxShadow: [
                            BoxShadow(
                              color:
                                  (_isAiSpeaking
                                          ? Colors.white
                                          : _glowGreenLight)
                                      .withValues(alpha: 0.32),
                              blurRadius: 18,
                              offset: const Offset(0, 6),
                            ),
                          ],
                        ),
                        child: AnimatedSwitcher(
                          duration: const Duration(milliseconds: 220),
                          transitionBuilder: (child, anim) => ScaleTransition(
                            scale: anim,
                            child: FadeTransition(opacity: anim, child: child),
                          ),
                          child: _isLoadingSpeech
                              ? const SizedBox(
                                  key: ValueKey('loading_speech'),
                                  width: 28,
                                  height: 28,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2.5,
                                    color: _bgDeepDark,
                                  ),
                                )
                              : _isAiSpeaking
                              ? const Icon(
                                  Icons.stop_rounded,
                                  key: ValueKey('stop_ai'),
                                  color: _bgDeepDark,
                                  size: 32,
                                )
                              : _isCallListening
                              ? const Icon(
                                  Icons.mic_rounded,
                                  key: ValueKey('listening_voice'),
                                  color: _bgDeepDark,
                                  size: 32,
                                )
                              : const Icon(
                                  Icons.mic_rounded,
                                  key: ValueKey('start_voice'),
                                  color: _bgDeepDark,
                                  size: 31,
                                ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 14,
                  vertical: 6,
                ),
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.14),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(
                    color: Colors.white.withValues(alpha: 0.28),
                  ),
                ),
                child: Text(
                  _isAiSpeaking
                      ? 'Speaking · tap to interrupt'
                      : _isLoadingSpeech || _isAgentThinking
                      ? 'Thinking...'
                      : _isCallListening
                      ? 'Live call · Listening'
                      : _isListening
                      ? 'Listening...'
                      : _handsFree
                      ? 'Live call · tap to talk'
                      : 'Start Speaking',
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 12.5,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}

class BottomCircleRevealClipper extends CustomClipper<Path> {
  final double progress;

  BottomCircleRevealClipper({required this.progress});

  @override
  Path getClip(Size size) {
    final center = Offset(size.width / 2, size.height - 44);
    final maxRadius =
        math.sqrt(math.pow(size.width / 2, 2) + math.pow(size.height, 2)) + 32;
    final currentRadius = maxRadius * progress;

    return Path()
      ..addOval(Rect.fromCircle(center: center, radius: currentRadius));
  }

  @override
  bool shouldReclip(covariant BottomCircleRevealClipper oldClipper) {
    return oldClipper.progress != progress;
  }
}

class _LocalNav {
  final int tab;
  final String label;
  const _LocalNav(this.tab, this.label);
}
