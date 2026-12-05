import 'dart:async';
import 'dart:math' as math;
import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../services/app_state.dart';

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
  static const Color _bgDeepDark = Color(0xFF010D00);
  static const Color _bgMidDark = Color(0xFF031800);
  static const Color _glowGreenLight = Color(0xFF4ADE80);
  static const Color _glowGreenMid = Color(0xFF15803D);

  late final AnimationController _revealController;
  late final Animation<double> _revealAnimation;
  late final AnimationController _glowController;
  late final AnimationController _voiceWaveController;

  late final FixedExtentScrollController _wheelController;

  Timer? _wordTimer;
  List<String> _allWords = [];
  int _visibleWordCount = 0;

  bool _isMuted = false;
  bool _isSpeakerOn = true;
  bool _isAiSpeaking = true;
  bool _isClosing = false;
  bool _isSelectingLanguage = false;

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
        'Hello! I am listening. Ask me anything about your crops, soil health, or drone scans.',
    'Hindi':
        'नमस्ते! मैं सुन रहा हूँ। अपनी फसल, मिट्टी या ड्रोन स्कैन के बारे में कुछ भी पूछें।',
    'Marathi':
        'नमस्कार! मी ऐकत आहे. तुमच्या पिकाबद्दल, मातीबद्दल किंवा ड्रोन स्कॅनबद्दल काहीही विचारा.',
    'Gujarati':
        'નમસ્તે! હું સાંભળી રહ્યો છું. તમારા પાક, જમીન અથવા ડ્રોન સ્કેન વિશે કંઈપણ પૂછો.',
    'Punjabi':
        'ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ ਸੁਣ ਰਿਹਾ ਹਾਂ। ਆਪਣੀ ਫ਼ਸਲ, ਮਿੱਟੀ ਜਾਂ ਡਰੋਨ ਸਕੈਨ ਬਾਰੇ ਕੁਝ ਵੀ ਪੁੱਛੋ।',
    'Tamil':
        'வணக்கம்! நான் கேட்கிறேன். உங்கள் பயிர், மண் வளம் அல்லது ட்ரோன் ஸ்கேன் பற்றி எதையும் கேளுங்கள்.',
    'Telugu':
        'నమస్కారం! నేను వింటున్నాను. మీ పంటలు, నేల ఆరోగ్యం లేదా డ్రోన్ స్కాన్‌ల గురించి ఏదైనా అడగండి.',
    'Kannada':
        'ನಮಸ್ಕಾರ! ನಾನು ಕೇಳುತ್ತಿದ್ದೇನೆ. ನಿಮ್ಮ ಬೆಳೆ, ಮಣ್ಣು ಅಥವಾ ಡ್ರೋನ್ ಸ್ಕ್ಯಾನ್ ಬಗ್ಗೆ ಏನನ್ನಾದರೂ ಕೇಳಿ.',
  };

  @override
  void initState() {
    super.initState();

    _wheelController = FixedExtentScrollController(initialItem: 0);

    _revealController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 720
      ),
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
      if (mounted) {
        _revealController.forward();
      }
    });

    Future.delayed(const Duration(milliseconds: 340), () {
      if (!mounted) return;
      final initialText =
          widget.prefilledPrompt ?? _welcomePrompts[_selectedLanguage]!;
      _streamTextWordByWord(initialText);
    });
  }

  @override
  void dispose() {
    _wordTimer?.cancel();
    _wheelController.dispose();
    _revealController.dispose();
    _glowController.dispose();
    _voiceWaveController.dispose();
    super.dispose();
  }

  void _streamTextWordByWord(String fullText) {
    _wordTimer?.cancel();
    final words = fullText.trim().split(RegExp(r'\s+'));
    setState(() {
      _allWords = words;
      _visibleWordCount = 0;
      _isAiSpeaking = true;
    });

    _wordTimer = Timer.periodic(const Duration(milliseconds: 95), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      if (_visibleWordCount < _allWords.length) {
        setState(() {
          _visibleWordCount++;
        });
      } else {
        timer.cancel();
        if (mounted) {
          setState(() {
            _isAiSpeaking = false;
          });
        }
      }
    });
  }

  Future<void> _handleClose() async {
    if (_isClosing) return;
    _isClosing = true;
    HapticFeedback.lightImpact();
    _wordTimer?.cancel();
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
      _isMuted = false;
    });

    try {
      appState.setLanguage(chosen.code);
    } catch (_) {}

    _streamTextWordByWord(
      _welcomePrompts[chosen.name] ?? _welcomePrompts['English']!,
    );
  }

  void _toggleMute() {
    HapticFeedback.mediumImpact();
    setState(() {
      _isMuted = !_isMuted;
      if (_isMuted) {
        _wordTimer?.cancel();
        _isAiSpeaking = false;
      }
    });

    if (_isMuted) {
      setState(() {
        _allWords = ['Microphone', 'muted'];
        _visibleWordCount = 2;
      });
    } else {
      _streamTextWordByWord(
        _welcomePrompts[_selectedLanguage] ?? _welcomePrompts['English']!,
      );
    }
  }

  void _toggleSpeaker() {
    HapticFeedback.selectionClick();
    setState(() {
      _isSpeakerOn = !_isSpeakerOn;
    });
  }

  void _onCenterVoiceAction() {
    HapticFeedback.mediumImpact();
    if (_isSelectingLanguage) {
      setState(() {
        _isSelectingLanguage = false;
      });
      return;
    }

    if (_isAiSpeaking) {
      _wordTimer?.cancel();
      setState(() {
        _isAiSpeaking = false;
        _isMuted = false;
      });
    } else {
      setState(() {
        _isMuted = false;
      });
      _streamTextWordByWord(
        _welcomePrompts[_selectedLanguage] ?? _welcomePrompts['English']!,
      );
    }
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
                        const Color(0xFF000700),
                      ],
                      stops: const [0.0, 0.58, 1.0],
                    ),
                  ),
                ),
              ),

              // 2. Smooth Gemini-style bottom light-green radial glow
              Positioned.fill(
                child: AnimatedBuilder(
                  animation: _glowController,
                  builder: (context, _) {
                    final angle = _glowController.value * 2 * math.pi;
                    final driftX1 = math.sin(angle) * 0.55;
                    final driftX2 = math.cos(angle * 0.8) * 0.50;
                    final pulse = 0.5 + 0.5 * math.sin(angle * 3);

                    final baseOpacity = _isMuted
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
                                        alpha: baseOpacity),
                                    _glowGreenMid.withValues(
                                        alpha: baseOpacity * 0.55),
                                    Colors.transparent,
                                  ],
                                  stops: const [0.0, 0.48, 1.0],
                                ),
                              ),
                            ),
                          ),
                          // Secondary counter-drifting mint lobe
                          Align(
                            alignment: Alignment.bottomCenter,
                            child: Container(
                              height: MediaQuery.of(context).size.height * 0.42,
                              decoration: BoxDecoration(
                                gradient: RadialGradient(
                                  center: Alignment(driftX2, 1.22),
                                  radius: 0.95,
                                  colors: [
                                    const Color(0xFF86EFAC).withValues(
                                        alpha: baseOpacity * 0.75),
                                    _glowGreenLight.withValues(
                                        alpha: baseOpacity * 0.35),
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
                                        alpha: baseOpacity * 0.65),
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
                  padding:
                      const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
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
                                  scale: Tween<double>(begin: 0.92, end: 1.0)
                                      .animate(animation),
                                  child: child,
                                ),
                              );
                            },
                            child: _isSelectingLanguage
                                ? _buildInlineLanguageWheel(appState)
                                : Padding(
                                    key: const ValueKey('voice_transcript'),
                                    padding: const EdgeInsets.symmetric(
                                        horizontal: 14),
                                    child: _buildWordByWordText(),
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
                                  : Icons.phone_in_talk_rounded,
                              isActive: _isSpeakerOn,
                              activeColor: _glowGreenLight,
                              onTap: _toggleSpeaker,
                            ),
                            const SizedBox(width: 28),
                            _buildCenterVoiceButton(),
                            const SizedBox(width: 28),
                            _buildMuteControlButton(),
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
                    final opacity =
                        (1.0 - (distance * 0.30)).clamp(0.20, 1.0);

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
                                        ? const Color(0xFF86EFAC)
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
                colors: [
                  Color(0xFF4ADE80),
                  Color(0xFF16A34A),
                ],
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
                border: Border.all(
                  color: Colors.white.withValues(alpha: 0.14),
                ),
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
                color: _isMuted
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
        final ringScale = _isMuted ? 1.0 : (1.0 + 0.08 * wave);

        return GestureDetector(
          onTap: _onCenterVoiceAction,
          child: Stack(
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
                        .withValues(alpha: _isMuted ? 0.04 : 0.12),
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
                                const Color(0xFF16A34A),
                              ],
                      ),
                      border: Border.all(
                        color: Colors.white.withValues(alpha: 0.65),
                        width: 1.6,
                      ),
                      boxShadow: [
                        BoxShadow(
                          color: (_isAiSpeaking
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
                      child: _isAiSpeaking
                          ? const Icon(
                              Icons.stop_rounded,
                              key: ValueKey('stop_ai'),
                              color: _bgDeepDark,
                              size: 32,
                            )
                          : const Icon(
                              Icons.mic_rounded,
                              key: ValueKey('voice_in'),
                              color: Colors.white,
                              size: 31,
                            ),
                    ),
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _buildMuteControlButton() {
    return ClipOval(
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 16, sigmaY: 16),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            onTap: _toggleMute,
            customBorder: const CircleBorder(),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 240),
              curve: Curves.easeOutCubic,
              width: 50,
              height: 50,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: _isMuted
                    ? const Color(0xFFDC2626)
                    : const Color(0xFFEF4444).withValues(alpha: 0.16),
                border: Border.all(
                  color: _isMuted
                      ? const Color(0xFFFCA5A5)
                      : const Color(0xFFEF4444).withValues(alpha: 0.55),
                  width: 1.4,
                ),
                boxShadow: _isMuted
                    ? [
                        BoxShadow(
                          color: const Color(0xFFEF4444).withValues(alpha: 0.45),
                          blurRadius: 14,
                          offset: const Offset(0, 4),
                        ),
                      ]
                    : [],
              ),
              child: AnimatedSwitcher(
                duration: const Duration(milliseconds: 200),
                transitionBuilder: (child, anim) => ScaleTransition(
                  scale: anim,
                  child: child,
                ),
                child: Icon(
                  _isMuted ? Icons.mic_off_rounded : Icons.mic_none_rounded,
                  key: ValueKey(_isMuted),
                  color: _isMuted ? Colors.white : const Color(0xFFFCA5A5),
                  size: 21,
                ),
              ),
            ),
          ),
        ),
      ),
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
      ..addOval(
        Rect.fromCircle(center: center, radius: currentRadius),
      );
  }

  @override
  bool shouldReclip(covariant BottomCircleRevealClipper oldClipper) {
    return oldClipper.progress != progress;
  }
}