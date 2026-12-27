import 'package:flutter/material.dart';
import 'package:audioplayers/audioplayers.dart';

import '../services/app_state.dart';
import '../services/sarvam_service.dart';

class HomeAiChatbot extends StatefulWidget {
  const HomeAiChatbot({super.key});

  @override
  State<HomeAiChatbot> createState() => _HomeAiChatbotState();
}

class _HomeAiChatbotState extends State<HomeAiChatbot> {
  static const _voiceGreen = Color(0xFF078A48);

  final TextEditingController _inputController = TextEditingController();
  final ScrollController _scrollController = ScrollController();
  final AudioPlayer _audioPlayer = AudioPlayer();

  bool _isPlayingAudio = false;
  bool _isLoadingAi = false;
  String? _currentlyPlayingMsgId;

  final SarvamService _sarvamService = SarvamService();

  final List<Map<String, String>> _availableLanguages = [
    {'code': 'en', 'label': 'English'},
    {'code': 'hi', 'label': 'हिन्दी'},
    {'code': 'mr', 'label': 'मराठी'},
    {'code': 'gu', 'label': 'ગુજરાતી'},
    {'code': 'pa', 'label': 'ਪੰਜਾਬੀ'},
    {'code': 'kn', 'label': 'ಕನ್ನಡ'},
    {'code': 'te', 'label': 'తెలుగు'},
  ];

  @override
  void initState() {
    super.initState();
    _audioPlayer.onPlayerComplete.listen((_) {
      if (mounted) {
        setState(() {
          _isPlayingAudio = false;
          _currentlyPlayingMsgId = null;
        });
      }
    });
    // Add welcome message after first frame if history is empty
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final appState = AppStateProvider.of(context);
      if (appState.chatHistory.isEmpty) {
        appState.addChatMessage({
          'id': 'welcome_msg',
          'isUser': false,
          'text': 'Welcome to Agrivyaan! I am your AI Farming Assistant. Ask me anything about farming, or say "how to use" to learn about app features. I can reply in Hindi, Marathi, Gujarati, Punjabi, Kannada, or Telugu with Sarvam voice.',
          'timestamp': DateTime.now().toIso8601String(),
        });
      }
    });
  }

  @override
  void dispose() {
    _audioPlayer.dispose();
    _inputController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final lang = appState.currentLanguage;

    final messagesList = appState.chatHistory;

    final quickPrompts = [
      appState.translate('prompt_health'),
      appState.translate('prompt_weather'),
      appState.translate('prompt_zone'),
      appState.translate('prompt_blight'),
    ];

    return Container(
      margin: const EdgeInsets.symmetric(vertical: 8),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.06),
            blurRadius: 15,
            offset: const Offset(0, 6),
          ),
        ],
        border: Border.all(color: Colors.green.shade100, width: 1.5),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          // Header Bar
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 12),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                colors: [_voiceGreen, Colors.green.shade700],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              borderRadius: const BorderRadius.vertical(
                top: Radius.circular(18),
              ),
            ),
            child: Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: Colors.white.withOpacity(0.2),
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(
                    Icons.psychology,
                    color: Colors.white,
                    size: 22,
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              appState.translate('ai_assistant'),
                              style: const TextStyle(
                                color: Colors.white,
                                fontWeight: FontWeight.bold,
                                fontSize: 16,
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ],
                      ),
                      Text(
                        appState.translate('ai_assistant_sub'),
                        style: TextStyle(
                          color: Colors.white.withOpacity(0.9),
                          fontSize: 11,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                  ),
                ),
                // Language Dropdown selector right inside chatbot
                PopupMenuButton<String>(
                  icon: Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 8,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: Colors.white.withOpacity(0.2),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(
                          Icons.translate,
                          color: Colors.white,
                          size: 14,
                        ),
                        const SizedBox(width: 4),
                        Text(
                          lang.toUpperCase(),
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 12,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        const Icon(
                          Icons.arrow_drop_down,
                          color: Colors.white,
                          size: 16,
                        ),
                      ],
                    ),
                  ),
                  onSelected: (newLang) {
                    appState.setLanguage(newLang);
                  },
                  itemBuilder: (context) {
                    return _availableLanguages.map((l) {
                      final isSel = l['code'] == lang;
                      return PopupMenuItem<String>(
                        value: l['code'],
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text(
                              l['label']!,
                              style: TextStyle(
                                fontWeight: isSel
                                    ? FontWeight.bold
                                    : FontWeight.normal,
                                color: isSel ? _voiceGreen : Colors.black87,
                              ),
                            ),
                            if (isSel)
                              const Icon(
                                Icons.check,
                                color: _voiceGreen,
                                size: 16,
                              ),
                          ],
                        ),
                      );
                    }).toList();
                  },
                ),
                const SizedBox(width: 4),
                IconButton(
                  icon: const Icon(
                    Icons.delete_outline,
                    color: Colors.white,
                    size: 18,
                  ),
                  tooltip: 'Clear History',
                  onPressed: () {
                    appState.clearChatHistory();
                  },
                ),
              ],
            ),
          ),

          // Messages Box
          Container(
            constraints: const BoxConstraints(maxHeight: 250),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            child: ListView.builder(
              controller: _scrollController,
              shrinkWrap: true,
              itemCount: messagesList.length,
              itemBuilder: (context, index) {
                final msg = messagesList[index];
                final isUser = msg['isUser'] as bool;
                final msgId = msg['id'] as String;
                final isThisPlaying =
                    _currentlyPlayingMsgId == msgId && _isPlayingAudio;

                return Align(
                  alignment: isUser
                      ? Alignment.centerRight
                      : Alignment.centerLeft,
                  child: Container(
                    margin: const EdgeInsets.only(bottom: 10),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 14,
                      vertical: 10,
                    ),
                    constraints: BoxConstraints(
                      maxWidth: MediaQuery.of(context).size.width * 0.78,
                    ),
                    decoration: BoxDecoration(
                      color: isUser ? _voiceGreen : Colors.grey.shade100,
                      borderRadius: BorderRadius.only(
                        topLeft: const Radius.circular(16),
                        topRight: const Radius.circular(16),
                        bottomLeft: Radius.circular(isUser ? 16 : 2),
                        bottomRight: Radius.circular(isUser ? 2 : 16),
                      ),
                      border: isUser
                          ? null
                          : Border.all(color: Colors.grey.shade300),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          msg['text'] as String,
                          style: TextStyle(
                            color: isUser ? Colors.white : Colors.black87,
                            fontSize: 13.5,
                            height: 1.35,
                          ),
                        ),
                        if (!isUser) ...[
                          const SizedBox(height: 6),
                          InkWell(
                            onTap: () => _toggleTtsAudio(
                              msg['text'] as String,
                              msgId,
                              lang,
                            ),
                            child: Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 8,
                                vertical: 4,
                              ),
                              decoration: BoxDecoration(
                                color: isThisPlaying
                                    ? Colors.amber.shade100
                                    : Colors.green.shade50,
                                borderRadius: BorderRadius.circular(10),
                                border: Border.all(
                                  color: isThisPlaying
                                      ? Colors.amber.shade600
                                      : Colors.green.shade300,
                                ),
                              ),
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Icon(
                                    isThisPlaying
                                        ? Icons.stop_circle
                                        : Icons.volume_up,
                                    size: 14,
                                    color: isThisPlaying
                                        ? Colors.amber.shade900
                                        : Colors.green.shade800,
                                  ),
                                  const SizedBox(width: 4),
                                  Text(
                                    isThisPlaying
                                        ? appState.translate('stop_audio')
                                        : appState.translate('listen_audio'),
                                    style: TextStyle(
                                      fontSize: 10.5,
                                      fontWeight: FontWeight.bold,
                                      color: isThisPlaying
                                          ? Colors.amber.shade900
                                          : Colors.green.shade800,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                );
              },
            ),
          ),

          // Loading AI Indicator
          if (_isLoadingAi)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
              child: Row(
                children: [
                  const SizedBox(
                    width: 14,
                    height: 14,
                    child: CircularProgressIndicator(
                      strokeWidth: 2,
                      color: _voiceGreen,
                    ),
                  ),
                  const SizedBox(width: 8),
                  Text(
                    'Preparing your answer...',
                    style: TextStyle(
                      fontSize: 11,
                      fontStyle: FontStyle.italic,
                      color: Colors.grey.shade600,
                    ),
                  ),
                ],
              ),
            ),

          // Quick Suggestion Chips
          SizedBox(
            height: 42,
            child: ListView.builder(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 10),
              itemCount: quickPrompts.length,
              itemBuilder: (context, idx) {
                return Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 4),
                  child: ActionChip(
                    label: Text(
                      quickPrompts[idx],
                      style: const TextStyle(
                        fontSize: 11,
                        color: Colors.black87,
                      ),
                    ),
                    backgroundColor: Colors.grey.shade50,
                    side: BorderSide(color: Colors.green.shade200),
                    onPressed: () {
                      _sendMessage(quickPrompts[idx], appState);
                    },
                  ),
                );
              },
            ),
          ),

          const SizedBox(height: 4),

          // Input controls
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
            decoration: BoxDecoration(
              color: Colors.grey.shade50,
              borderRadius: const BorderRadius.vertical(
                bottom: Radius.circular(18),
              ),
              border: Border(top: BorderSide(color: Colors.grey.shade200)),
            ),
            child: Row(
              children: [
                // Text Input
                Expanded(
                  child: TextField(
                    controller: _inputController,
                    decoration: InputDecoration(
                      hintText: appState.translate('type_question'),
                      hintStyle: TextStyle(
                        fontSize: 12,
                        color: Colors.grey.shade500,
                      ),
                      border: InputBorder.none,
                      contentPadding: const EdgeInsets.symmetric(horizontal: 8),
                    ),
                    onSubmitted: (val) {
                      if (val.trim().isNotEmpty) {
                        _sendMessage(val.trim(), appState);
                      }
                    },
                  ),
                ),

                // Send Button
                IconButton(
                  icon: const Icon(
                    Icons.send_rounded,
                    color: _voiceGreen,
                    size: 22,
                  ),
                  onPressed: () {
                    final text = _inputController.text.trim();
                    if (text.isNotEmpty) {
                      _sendMessage(text, appState);
                    }
                  },
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  void _sendMessage(String query, AppState appState) async {
    if (_isLoadingAi || query.trim().isEmpty) return;
    final msgId = DateTime.now().millisecondsSinceEpoch.toString();

    appState.addChatMessage({
      'id': 'user_$msgId',
      'isUser': true,
      'text': query,
      'timestamp': DateTime.now().toIso8601String(),
    });

    setState(() {
      _inputController.clear();
      _isLoadingAi = true;
    });
    _scrollToBottom();

    String response;
    var shouldPlayAudio = false;
    try {
      response = await _sarvamService.generateFarmerResponse(
        query: query,
        languageCode: appState.currentLanguage,
        profile: appState.currentProfile,
        fields: appState.fields,
        chatHistory: appState.chatHistory,
      );
      shouldPlayAudio = true;
    } catch (error, stackTrace) {
      debugPrint('Chatbot response error: $error\n$stackTrace');
      response =
          'Sorry, I couldn’t prepare a response right now. Please try again.';
    } finally {
      if (mounted) {
        setState(() => _isLoadingAi = false);
      }
    }

    if (!mounted) return;

    final botMsgId = 'bot_$msgId';
    appState.addChatMessage({
      'id': botMsgId,
      'isUser': false,
      'text': response,
      'timestamp': DateTime.now().toIso8601String(),
    });
    _scrollToBottom();

    // Only play generated responses. Error messages should stay quiet.
    if (shouldPlayAudio) {
      _toggleTtsAudio(response, botMsgId, appState.currentLanguage);
    }
  }

  void _toggleTtsAudio(String text, String msgId, String langCode) async {
    if (_currentlyPlayingMsgId == msgId && _isPlayingAudio) {
      await _audioPlayer.stop();
      setState(() {
        _isPlayingAudio = false;
        _currentlyPlayingMsgId = null;
      });
      return;
    }

    await _audioPlayer.stop();
    setState(() {
      _isPlayingAudio = true;
      _currentlyPlayingMsgId = msgId;
    });

    try {
      final audioBytes = await _sarvamService.textToSpeech(
        text: text,
        languageCode: langCode,
      );
      if (audioBytes == null) {
        throw const SarvamApiException('Sarvam returned no speech audio.');
      }
      if (mounted) {
        await _audioPlayer.play(
          BytesSource(audioBytes, mimeType: 'audio/wav'),
        );
      }
    } catch (e) {
      debugPrint('Sarvam voice reply failed: $e');
      if (mounted) {
        _showVoiceError('Voice reply failed: $e');
        setState(() {
          _isPlayingAudio = false;
          _currentlyPlayingMsgId = null;
        });
      }
    }
  }

  void _showVoiceError(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(content: Text(message), behavior: SnackBarBehavior.floating),
      );
  }

  void _scrollToBottom() {
    Future.delayed(const Duration(milliseconds: 150), () {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        );
      }
    });
  }
}
