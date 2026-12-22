import 'dart:math' as math;
import 'dart:ui';

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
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

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> with TickerProviderStateMixin {
  static const Color _bgDeepDark = Color(0xFF04101F);
  static const Color _bgMidDark = Color(0xFF0B1F3A);
  static const Color _glowGreenLight = Color(0xFF60A5FA);
  static const Color _glowGreenMid = Color(0xFF1D4ED8);

  late final AnimationController _revealController;
  late final Animation<double> _revealAnimation;
  late final AnimationController _glowController;
  late final AnimationController _voiceWaveController;
  final stt.SpeechToText _speech = stt.SpeechToText();
  bool _isListening = false;
  bool _speechInitialized = false;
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
  final AudioPlayer _audioPlayer = AudioPlayer();
  final SarvamService _sarvamService = SarvamService();

  List<String> _allWords = [];
  int _visibleWordCount = 0;

  bool _isSpeakerOn = true;
  bool _isAiSpeaking = false;
  bool _isLoadingSpeech = false;
  bool _isAgentThinking = false;
  Map<String, dynamic>? _agentContext;
  final String _agentSessionId =
      'voice_${DateTime.now().microsecondsSinceEpoch}';
  bool _isClosing = false;
  bool _isSelectingLanguage = false;
  int _speechRequestId = 0;
  String _currentSpeechText = '';

  String _selectedLanguage = 'English';
  int _focusedLanguageIndex = 0;

  static const List<LanguageOption> _languages = [
    LanguageOption(name: 'English', nativeName: 'English', code: 'en'),
    LanguageOption(name: 'Hindi', nativeName: 'हिन्दी', code: 'hi'),
    LanguageOption(name: 'Marathi', nativeName: 'मराठी', code: 'mr'),
    LanguageOption(name: 'Gujarati', nativeName: 'ગુજરાતી', code: 'gu'),
    LanguageOption(name: 'Punjabi', nativeName: 'ਪੰਜਾਬੀ', code: 'pa'),
    LanguageOption(name: 'Tamil', nativeName: 'தமிழ்', code: 'ta'),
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
    'Tamil': 'வணக்கம்! உங்கள் பயிர், மண் வளம் மற்றும் ட்ரோன் ஸ்கேன் குறித்து உதவுகிறேன்.',
    'Telugu':
        'నమస్కారం! మీ పంటలు, నేల ఆరోగ్యం, డ్రోన్ స్కాన్‌లలో సహాయం చేస్తాను.',
    'Kannada': 'ನಮಸ್ಕಾರ! ನಿಮ್ಮ ಬೆಳೆ, ಮಣ್ಣು ಮತ್ತು ಡ್ರೋನ್ ಸ್ಕ್ಯಾನ್ ಕುರಿತು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.',
  };

  @override
  void initState() {
    super.initState();

    _wheelController = FixedExtentScrollController(initialItem: 0);

    _audioPlayer.onPlayerStateChanged.listen((state) {
      if (mounted) {
        setState(() => _isAiSpeaking = state == PlayerState.playing);
      }
    });
    _audioPlayer.onPlayerComplete.listen((_) {
      if (mounted) setState(() => _isAiSpeaking = false);
    });

    _revealController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 720),
      reverseDuration: const Duration(milliseconds: 480),
    );
    _revealAnimation = CurvedAnimation(
      parent: _revealController,
      curve: Curves.easeOutQuart,
      reverseCurve: Curves.easeInCubic,
    );

    _glowController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 5200),
    )..repeat();

    _voiceWaveController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1400),
    )..repeat(reverse: true);

    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _revealController.forward();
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
    _audioPlayer.dispose();
    _wheelController.dispose();
    _revealController.dispose();
    _glowController.dispose();
    _voiceWaveController.dispose();
    super.dispose();
  }

  Future<void> _playSpeech(String text, String languageCode) async {
    final trimmedText = text.trim();
    if (trimmedText.isEmpty) return;

    final requestId = ++_speechRequestId;
    final words = trimmedText.split(RegExp(r'\s+'));
    setState(() {
      _currentSpeechText = trimmedText;
      _allWords = words;
      _visibleWordCount = words.length;
      _isLoadingSpeech = true;
      _isAiSpeaking = false;
    });

    try {
      await _audioPlayer.stop();
      final audio = await _sarvamService
          .textToSpeech(text: trimmedText, languageCode: languageCode)
          .timeout(const Duration(seconds: 30));
      if (!mounted || requestId != _speechRequestId) return;
      if (audio == null || audio.isEmpty) {
        throw const SarvamApiException('Sarvam returned no speech audio.');
      }
      await _audioPlayer.play(BytesSource(audio, mimeType: 'audio/wav'));
    } catch (error) {
      if (mounted && requestId == _speechRequestId) {
        ScaffoldMessenger.of(context)
          ..hideCurrentSnackBar()
          ..showSnackBar(
            SnackBar(
              content: Text('Sarvam voice reply failed: $error'),
              behavior: SnackBarBehavior.floating,
            ),
          );
      }
    } finally {
      if (mounted && requestId == _speechRequestId) {
        setState(() => _isLoadingSpeech = false);
      }
    }
  }

  Future<void> _handleClose() async {
    if (_isClosing) return;
    _isClosing = true;
    HapticFeedback.lightImpact();
    _speechRequestId++;
    await _audioPlayer.stop();
    await _revealController.reverse();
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

    setState(() {
      _isSelectingLanguage = !_isSelectingLanguage;
      _focusedLanguageIndex = currentIdx;
    });

    if (_isSelectingLanguage) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_wheelController.hasClients) {
          _wheelController.jumpToItem(currentIdx);
        }
      });
    }
  }

  void _confirmLanguageSelection(AppState appState) {
    HapticFeedback.mediumImpact();
    final chosen = _languages[_focusedLanguageIndex];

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
      return;
    }

    if (_isListening) {
      await _stopListeningAndProcess();
      return;
    }

    if (_isAgentThinking) return;

    if (_isAiSpeaking || _isLoadingSpeech) {
      _speechRequestId++;
      await _audioPlayer.stop();
      if (mounted) {
        setState(() {
          _isAiSpeaking = false;
          _isLoadingSpeech = false;
        });
      }
      // One tap on the mic should interrupt the assistant and start listening
      // immediately instead of only stopping playback.
      await _startListening();
      return;
    }

    await _startListening();
  }

  Future<void> _startListening() async {
    final language = _languages.firstWhere(
      (option) => option.name == _selectedLanguage,
      orElse: () => _languages.first,
    );

    if (!_speechInitialized) {
      _speechInitialized = await _speech.initialize(
        onStatus: (status) {
          if (status == 'done' &&
              _isListening &&
              _lastRecognizedWords.trim().isNotEmpty &&
              mounted) {
            _stopListeningAndProcess();
          }
        },
        onError: (error) {
          if (mounted) {
            setState(() {
              _isListening = false;
              _currentSpeechText =
                  'Voice input error (${error.errorMsg}). Tap Start Speaking to retry.';
            });
          }
        },
      );
    }

    if (!_speechInitialized) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Microphone permission is required for voice input.'),
          ),
        );
      }
      return;
    }

    String? matchedLocale;
    try {
      final locales = await _speech.locales();
      final wanted = language.code.replaceAll('-', '_').toLowerCase();
      for (final loc in locales) {
        if (loc.localeId.toLowerCase() == wanted ||
            loc.localeId.toLowerCase().startsWith(wanted.split('_').first)) {
          matchedLocale = loc.localeId;
          break;
        }
      }
    } catch (_) {}

    _lastRecognizedWords = '';
    setState(() {
      _isListening = true;
      _currentSpeechText = 'Listening...';
    });

    await _speech.listen(
      localeId: matchedLocale,
      listenFor: const Duration(seconds: 25),
      pauseFor: const Duration(seconds: 4),
      onResult: (result) {
        if (!mounted) return;
        setState(() {
          _lastRecognizedWords = result.recognizedWords;
          if (_lastRecognizedWords.isNotEmpty) {
            _currentSpeechText = _lastRecognizedWords;
          }
        });
        if (result.finalResult && _isListening) {
          _stopListeningAndProcess();
        }
      },
    );
  }

  Future<void> _stopListeningAndProcess() async {
    if (!_isListening) return;
    await _speech.stop();
    if (!mounted) return;
    setState(() => _isListening = false);

    final spoken = _lastRecognizedWords.trim();
    if (spoken.isEmpty) {
      setState(() {
        _currentSpeechText =
            "I didn't catch that. Tap Start Speaking and try again.";
      });
      return;
    }

    await _handleUserVoiceInput(spoken);
  }

  Future<void> _handleUserVoiceInput(String spokenText) async {
    if (_isAgentThinking) return;
    final appState = AppStateProvider.of(context);
    final language = _languages.firstWhere(
      (option) => option.name == _selectedLanguage,
      orElse: () => _languages.first,
    );

    // Crop adding is handled locally first so it never asks for a field and
    // still works when the backend is slow or offline.
    if (await _handleLocalCropVoice(spokenText, appState, language)) {
      return;
    }

    final localNav = _detectLocalNavigation(spokenText);
    if (localNav != null) {
      await _speakEnglish('Opening .', language);
      await _navigateToTab(localNav.tab);
      return;
    }

    if (mounted) {
      setState(() {
        _isAgentThinking = true;
        _currentSpeechText = 'Thinking...';
        _allWords = const ['Thinking...'];
        _visibleWordCount = 1;
      });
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
      // Network/config failures fall back to the old offline helper. Real
      // backend rejections (e.g. missing migration, validation) are spoken so
      // the farmer knows the action was not saved.
      final canFallback =
          e.isNetwork ||
          e.statusCode == null ||
          e.statusCode == 404 ||
          e.statusCode == 405;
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
    var agentInput = spokenText;
    if (language.code != 'en' && RegExp(r'[^\x00-\x7F]').hasMatch(spokenText)) {
      try {
        final translated = await _sarvamService.translateText(
          text: spokenText,
          sourceLang: language.code,
          targetLang: 'en',
        );
        if (translated.trim().isNotEmpty) agentInput = translated.trim();
      } catch (_) {
        // Keep the original speech if translation is unavailable.
      }
    }

    final data = await ApiService.agentMessage(
      message: agentInput,
      context: _agentContext,
      language: language.code,
      sessionId: _agentSessionId,
    );

    final intent = (data['intent'] ?? '').toString();
    if (intent == 'UNKNOWN') {
      // Let the legacy farming/help flow answer general questions the agent
      // does not recognise (stores, drone booking, farming tips, etc.).
      return null;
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

    await _speakEnglish(reply, language);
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

  Future<void> _navigateToTab(int tab) async {
    _speechRequestId++;
    await _audioPlayer.stop();
    if (!mounted) return;
    await _handleClose();
    AppShellController.tabIndex.value = tab;
  }

  Future<bool> _navigateFromAgent(List<Map<String, dynamic>> commands) async {
    for (final command in commands) {
      if ((command['type'] ?? '').toString() != 'navigate') continue;
      final route = (command['route'] ?? '').toString();
      final tab = AppShellController.tabForRoute(route);
      if (tab == null) continue;
      _speechRequestId++;
      await _audioPlayer.stop();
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
    final items = const [
      ('Crop Health', 'open crop health'),
      ('Add Crop', 'add crop'),
      ('Book Drone', 'book drone'),
      ('Profile', 'open profile'),
    ];
    return Wrap(
      alignment: WrapAlignment.center,
      spacing: 8,
      runSpacing: 8,
      children: [
        for (final item in items)
          ActionChip(
            label: Text(
              item.$1,
              style: const TextStyle(color: Colors.white, fontSize: 12),
            ),
            backgroundColor: Colors.white.withValues(alpha: 0.10),
            side: BorderSide(color: Colors.white.withValues(alpha: 0.20)),
            onPressed: () async {
              await _handleUserVoiceInput(item.$2);
            },
          ),
      ],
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
      child: AnimatedBuilder(
        animation: _revealAnimation,
        builder: (context, child) {
          final progress = _revealAnimation.value;
          if (progress >= 0.999) {
            return child!;
          }

          return ClipPath(
            clipper: BottomCircleRevealClipper(progress: progress),
            child: child,
          );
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
                      colors: [
                        _bgMidDark,
                        _bgDeepDark,
                        const Color(0xFF020814),
                      ],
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
                                        _buildWordByWordText(),
                                        const SizedBox(height: 18),
                                        _buildQuickActions(),
                                      ],
                                    ),
                                  ),
                          ),
                        ),
                      ),

                      // BOTTOM 3-BUTTON DOCK
                      Padding(
                        padding: const EdgeInsets.only(bottom: 24),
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
                            const SizedBox(width: 28),
                            _buildCenterVoiceButton(),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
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

    return Wrap(
      alignment: WrapAlignment.center,
      spacing: 7,
      runSpacing: 9,
      children: [
        for (int i = 0; i < visibleWords.length; i++)
          TweenAnimationBuilder<double>(
            key: ValueKey('${_allWords.hashCode}_$i'),
            duration: const Duration(milliseconds: 280),
            curve: Curves.easeOutCubic,
            tween: Tween<double>(begin: 0.0, end: 1.0),
            builder: (context, value, child) {
              return Opacity(
                opacity: value,
                child: Transform.translate(
                  offset: Offset(0, 10 * (1 - value)),
                  child: child,
                ),
              );
            },
            child: Text(
              visibleWords[i],
              style: TextStyle(
                color: !_isSpeakerOn
                    ? Colors.white.withValues(alpha: 0.55)
                    : Colors.white,
                fontSize: 26,
                fontWeight: FontWeight.w500,
                height: 1.38,
                letterSpacing: -0.35,
              ),
            ),
          ),
      ],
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
        final ringScale = _isAiSpeaking ? (1.0 + 0.08 * wave) : 1.0;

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
                              : const Icon(
                                  Icons.volume_up_rounded,
                                  key: ValueKey('play_voice'),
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
                  _isListening
                      ? 'Stop Listening'
                      : _isLoadingSpeech
                      ? 'Loading...'
                      : _isAiSpeaking
                      ? 'Stop Speaking'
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
