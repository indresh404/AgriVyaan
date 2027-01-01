import 'dart:async';
import 'dart:io';

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:path_provider/path_provider.dart';
import 'package:pdf/pdf.dart';
import 'package:pdf/widgets.dart' as pw;
import 'package:share_plus/share_plus.dart';

import '../models/backend_models.dart';
import '../models/field_explorer_models.dart';
import '../models/models.dart';
import '../services/app_shell_controller.dart';
import '../services/api_service.dart';
import '../services/app_state.dart';
import '../services/sarvam_service.dart';
import '../widgets/crop_field_map.dart';
import 'field_explorer_screen.dart';
import 'field_inquiries_screen.dart';
import 'field_navigation_screen.dart';
import 'stores_screen.dart';
import '../widgets/ai_highlight_anchor.dart';

class CropHealthScreen extends StatefulWidget {
  const CropHealthScreen({super.key});

  @override
  State<CropHealthScreen> createState() => _CropHealthScreenState();
}

class _CropHealthScreenState extends State<CropHealthScreen> {
  static const Map<String, Map<String, String>> _explanationTranslations = {
    'en': {
      'intro': 'Your selected field is {field} with {crop}, covering {area}.',
      'health': 'The current crop health score is {score} out of 100.',
      'counts':
          '{water} zone(s) need watering, and {spray} zone(s) should be checked for pests.',
      'zone': '{name}: estimated moisture is {moisture} percent. {status}',
      'overall':
          'Overall, the soil condition is {soil}. Check the highlighted zones before taking action.',
      'water': 'Moisture is low; check irrigation soon.',
      'spray': 'Inspect this zone for possible pests or leaf stress.',
      'drain': 'Soil looks too wet; check drainage.',
      'watch': 'Monitor this area and check irrigation requirements.',
      'ok': 'Conditions are currently looking good.',
      'north_zone': 'North zone',
      'east_zone': 'East zone',
      'south_zone': 'South zone',
      'west_zone': 'West zone',
      'soil_dry': 'Dry soil',
      'soil_slight': 'Slightly wet soil',
      'soil_wet': 'Wet soil',
      'soil_too_wet': 'Too wet',
      'crop_stage':
          'Crop stage is {stage}, {days} days since sowing, with {moisture} moisture.',
      'crop_stage_no_days':
          'Crop stage is {stage} with {moisture} moisture.',
      'suggestions_intro': 'Recommended suggestions:',
      'suggestion_item': '{title}. {detail}',
    },
    'hi': {
      'intro': 'आपका चुना हुआ खेत {field} है। यहाँ {crop} की फसल है और क्षेत्रफल {area} है।',
      'health': 'फसल स्वास्थ्य स्कोर 100 में से {score} है।',
      'counts': '{water} क्षेत्र में सिंचाई की जरूरत है और {spray} क्षेत्र में कीट निरीक्षण करें।',
      'zone': '{name}: अनुमानित नमी {moisture} प्रतिशत है। {status}',
      'overall': 'कुल मिलाकर मिट्टी की स्थिति {soil} है। कार्रवाई से पहले बताए गए क्षेत्रों की जाँच करें।',
      'water': 'नमी कम है; सिंचाई की जाँच करें।',
      'spray': 'संभावित कीट या पत्तियों के तनाव के लिए इस क्षेत्र का निरीक्षण करें।',
      'drain': 'मिट्टी बहुत गीली है; जल निकासी जाँचें।',
      'watch': 'इस क्षेत्र पर नज़र रखें और सिंचाई की जरूरत जाँचें।',
      'ok': 'अभी स्थिति ठीक दिख रही है।',
      'north_zone': 'उत्तर क्षेत्र',
      'east_zone': 'पूर्व क्षेत्र',
      'south_zone': 'दक्षिण क्षेत्र',
      'west_zone': 'पश्चिम क्षेत्र',
      'soil_dry': 'सूखी मिट्टी',
      'soil_slight': 'थोड़ी नम मिट्टी',
      'soil_wet': 'गीली मिट्टी',
      'soil_too_wet': 'बहुत गीली मिट्टी',
      'crop_stage':
          'फसल {stage} अवस्था में है (बुवाई के {days} दिन बाद) और नमी {moisture} है।',
      'crop_stage_no_days':
          'फसल {stage} अवस्था में है और नमी {moisture} है।',
      'suggestions_intro': 'मुख्य सुझाव:',
      'suggestion_item': '{title}। {detail}',
    },
    'mr': {
      'intro': 'तुमचे निवडलेले शेत {field} आहे. येथे {crop} पीक असून क्षेत्रफळ {area} आहे.',
      'health': 'सध्याचा पीक आरोग्य गुण 100 पैकी {score} आहे.',
      'counts': '{water} क्षेत्रांना पाणी देण्याची गरज आहे आणि {spray} क्षेत्रांची किडींसाठी तपासणी करा.',
      'zone': '{name}: अंदाजे ओलावा {moisture} टक्के आहे. {status}',
      'overall': 'एकूण मातीची स्थिती {soil} आहे. कृती करण्यापूर्वी दाखवलेल्या क्षेत्रांची तपासणी करा.',
      'water': 'ओलावा कमी आहे; सिंचन तपासा.',
      'spray': 'संभाव्य कीड किंवा पानांवरील ताणासाठी या क्षेत्राची तपासणी करा.',
      'drain': 'माती खूप ओली दिसते; निचरा तपासा.',
      'watch': 'या क्षेत्रावर लक्ष ठेवा आणि सिंचनाची गरज तपासा.',
      'ok': 'सध्या परिस्थिती चांगली दिसते.',
      'north_zone': 'उत्तर क्षेत्र',
      'east_zone': 'पूर्व क्षेत्र',
      'south_zone': 'दक्षिण क्षेत्र',
      'west_zone': 'पश्चिम क्षेत्र',
      'soil_dry': 'कोरडी माती',
      'soil_slight': 'थोडी ओली माती',
      'soil_wet': 'ओली माती',
      'soil_too_wet': 'अतिशय ओली माती',
      'crop_stage':
          'पीक {stage} अवस्थेत आहे (पेरणीपासून {days} दिवस) आणि ओलावा {moisture} आहे.',
      'crop_stage_no_days':
          'पीक {stage} अवस्थेत आहे आणि ओलावा {moisture} आहे.',
      'suggestions_intro': 'महत्त्वाच्या सूचना:',
      'suggestion_item': '{title}. {detail}',
    },
    'gu': {
      'intro': 'તમારું પસંદ કરેલું ખેતર {field} છે. અહીં {crop} પાક છે અને વિસ્તાર {area} છે.',
      'health': 'હાલનો પાક આરોગ્ય સ્કોર 100 માંથી {score} છે.',
      'counts': '{water} વિસ્તારમાં પાણી આપવાની જરૂર છે અને {spray} વિસ્તારમાં જીવાતની તપાસ કરો.',
      'zone': '{name}: અંદાજિત ભેજ {moisture} ટકા છે. {status}',
      'overall': 'કુલ મળીને જમીનની સ્થિતિ {soil} છે. પગલું લેતાં પહેલાં બતાવેલા વિસ્તારો તપાસો.',
      'water': 'ભેજ ઓછો છે; સિંચાઈ તપાસો.',
      'spray': 'શક્ય જીવાત અથવા પાંદડાના તણાવ માટે આ વિસ્તાર તપાસો.',
      'drain': 'જમીન વધુ ભીની લાગે છે; નિકાસ તપાસો.',
      'watch': 'આ વિસ્તાર પર નજર રાખો અને સિંચાઈની જરૂર તપાસો.',
      'ok': 'હાલની સ્થિતિ સારી લાગે છે.',
      'north_zone': 'ઉત્તર વિસ્તાર',
      'east_zone': 'પૂર્વ વિસ્તાર',
      'south_zone': 'દક્ષિણ વિસ્તાર',
      'west_zone': 'પશ્ચિમ વિસ્તાર',
      'soil_dry': 'સૂકી જમીન',
      'soil_slight': 'થોડી ભીની જમીન',
      'soil_wet': 'ભીની જમીન',
      'soil_too_wet': 'વધુ પડતી ભીની જમીન',
      'crop_stage':
          'પાક {stage} અવસ્થામાં છે (વાવણી પછી {days} દિવસ) અને ભેજ {moisture} છે.',
      'crop_stage_no_days':
          'પાક {stage} અવસ્થામાં છે અને ભેજ {moisture} છે.',
      'suggestions_intro': 'મુખ્ય સૂચનો:',
      'suggestion_item': '{title}. {detail}',
    },
    'pa': {
      'intro': 'ਤੁਹਾਡਾ ਚੁਣਿਆ ਖੇਤ {field} ਹੈ। ਇੱਥੇ {crop} ਦੀ ਫ਼ਸਲ ਹੈ ਅਤੇ ਰਕਬਾ {area} ਹੈ।',
      'health': 'ਮੌਜੂਦਾ ਫ਼ਸਲ ਸਿਹਤ ਸਕੋਰ 100 ਵਿੱਚੋਂ {score} ਹੈ।',
      'counts': '{water} ਖੇਤਰਾਂ ਨੂੰ ਪਾਣੀ ਦੀ ਲੋੜ ਹੈ ਅਤੇ {spray} ਖੇਤਰਾਂ ਵਿੱਚ ਕੀੜਿਆਂ ਦੀ ਜਾਂਚ ਕਰੋ।',
      'zone': '{name}: ਅੰਦਾਜ਼ਨ ਨਮੀ {moisture} ਫ਼ੀਸਦੀ ਹੈ। {status}',
      'overall': 'ਕੁੱਲ ਮਿਲਾ ਕੇ ਮਿੱਟੀ ਦੀ ਹਾਲਤ {soil} ਹੈ। ਕਾਰਵਾਈ ਤੋਂ ਪਹਿਲਾਂ ਦੱਸੇ ਖੇਤਰਾਂ ਦੀ ਜਾਂਚ ਕਰੋ।',
      'water': 'ਨਮੀ ਘੱਟ ਹੈ; ਸਿੰਚਾਈ ਦੀ ਜਾਂਚ ਕਰੋ।',
      'spray': 'ਸੰਭਾਵੀ ਕੀੜਿਆਂ ਜਾਂ ਪੱਤਿਆਂ ਦੇ ਤਣਾਅ ਲਈ ਇਸ ਖੇਤਰ ਦੀ ਜਾਂਚ ਕਰੋ।',
      'drain': 'ਮਿੱਟੀ ਬਹੁਤ ਗਿੱਲੀ ਲੱਗਦੀ ਹੈ; ਨਿਕਾਸ ਦੀ ਜਾਂਚ ਕਰੋ।',
      'watch': 'ਇਸ ਖੇਤਰ ਤੇ ਨਜ਼ਰ ਰੱਖੋ ਅਤੇ ਸਿੰਚਾਈ ਦੀ ਲੋੜ ਜਾਂਚੋ।',
      'ok': 'ਇਸ ਵੇਲੇ ਹਾਲਤ ਠੀਕ ਲੱਗਦੀ ਹੈ।',
      'north_zone': 'ਉੱਤਰੀ ਖੇਤਰ',
      'east_zone': 'ਪੂਰਬੀ ਖੇਤਰ',
      'south_zone': 'ਦੱਖਣੀ ਖੇਤਰ',
      'west_zone': 'ਪੱਛਮੀ ਖੇਤਰ',
      'soil_dry': 'ਸੁੱਕੀ ਮਿੱਟੀ',
      'soil_slight': 'ਹਲਕੀ ਗਿੱਲੀ ਮਿੱਟੀ',
      'soil_wet': 'ਗਿੱਲੀ ਮਿੱਟੀ',
      'soil_too_wet': 'ਬਹੁਤ ਜ਼ਿਆਦਾ ਗਿੱਲੀ ਮਿੱਟੀ',
      'crop_stage':
          'ਫ਼ਸਲ {stage} ਅਵਸਥਾ ਵਿੱਚ ਹੈ (ਬਿਜਾਈ ਤੋਂ {days} ਦਿਨ) ਅਤੇ ਨਮੀ {moisture} ਹੈ।',
      'crop_stage_no_days':
          'ਫ਼ਸਲ {stage} ਅਵਸਥਾ ਵਿੱਚ ਹੈ ਅਤੇ ਨਮੀ {moisture} ਹੈ।',
      'suggestions_intro': 'ਮੁੱਖ ਸੁਝਾਅ:',
      'suggestion_item': '{title}। {detail}',
    },
    'ta': {
      'intro': 'நீங்கள் தேர்ந்தெடுத்த வயல் {field}. இதில் {crop} பயிரிடப்பட்டுள்ளது; பரப்பளவு {area}.',
      'health': 'தற்போதைய பயிர் ஆரோக்கிய மதிப்பெண் 100-க்கு {score}.',
      'counts': '{water} பகுதிகளுக்கு நீர்ப்பாசனம் தேவை; {spray} பகுதிகளில் பூச்சிகளைச் சரிபார்க்கவும்.',
      'zone': '{name}: மதிப்பிடப்பட்ட ஈரப்பதம் {moisture} சதவீதம். {status}',
      'overall': 'மொத்தத்தில் மண்ணின் நிலை {soil}. நடவடிக்கை எடுக்கும் முன் குறிப்பிடப்பட்ட பகுதிகளைச் சரிபார்க்கவும்.',
      'water': 'ஈரப்பதம் குறைவாக உள்ளது; நீர்ப்பாசனத்தைச் சரிபார்க்கவும்.',
      'spray': 'பூச்சிகள் அல்லது இலை அழுத்தம் உள்ளதா என இந்தப் பகுதியைச் சரிபார்க்கவும்.',
      'drain': 'மண் மிகவும் ஈரமாக உள்ளது; வடிகாலைச் சரிபார்க்கவும்.',
      'watch': 'இந்தப் பகுதியைக் கண்காணித்து நீர்ப்பாசனத் தேவையைச் சரிபார்க்கவும்.',
      'ok': 'தற்போதைய நிலை நன்றாக உள்ளது.',
      'north_zone': 'வடக்குப் பகுதி',
      'east_zone': 'கிழக்குப் பகுதி',
      'south_zone': 'தெற்குப் பகுதி',
      'west_zone': 'மேற்குப் பகுதி',
      'soil_dry': 'வறண்ட மண்',
      'soil_slight': 'சற்றே ஈரமான மண்',
      'soil_wet': 'ஈரமான மண்',
      'soil_too_wet': 'மிகவும் ஈரமான மண்',
      'crop_stage':
          'பயிர் {stage} நிலையில் உள்ளது (விதைத்து {days} நாட்கள்), ஈரப்பதம் {moisture}.',
      'crop_stage_no_days':
          'பயிர் {stage} நிலையில் உள்ளது, ஈரப்பதம் {moisture}.',
      'suggestions_intro': 'பரிந்துரைக்கப்பட்ட நடவடிக்கைகள்:',
      'suggestion_item': '{title}. {detail}',
    },
    'te': {
      'intro': 'మీరు ఎంచుకున్న పొలం {field}. ఇందులో {crop} పంట ఉంది; విస్తీర్ణం {area}.',
      'health': 'ప్రస్తుత పంట ఆరోగ్య స్కోరు 100లో {score}.',
      'counts': '{water} ప్రాంతాలకు నీరు అవసరం; {spray} ప్రాంతాల్లో పురుగులను పరిశీలించండి.',
      'zone': '{name}: అంచనా తేమ {moisture} శాతం. {status}',
      'overall': 'మొత్తంగా నేల పరిస్థితి {soil}. చర్య తీసుకునే ముందు సూచించిన ప్రాంతాలను పరిశీలించండి.',
      'water': 'తేమ తక్కువగా ఉంది; నీటిపారుదలను పరిశీలించండి.',
      'spray': 'పురుగులు లేదా ఆకుల ఒత్తిడి కోసం ఈ ప్రాంతాన్ని పరిశీలించండి.',
      'drain': 'నేల చాలా తడిగా ఉంది; నీటి పారుదలని పరిశీలించండి.',
      'watch': 'ఈ ప్రాంతాన్ని గమనించి నీటి అవసరాన్ని పరిశీలించండి.',
      'ok': 'ప్రస్తుత పరిస్థితి బాగుంది.',
      'north_zone': 'ఉత్తర ప్రాంతం',
      'east_zone': 'తూర్పు ప్రాంతం',
      'south_zone': 'దక్షిణ ప్రాంతం',
      'west_zone': 'పడమర ప్రాంతం',
      'soil_dry': 'పొడి నేల',
      'soil_slight': 'కొద్దిగా తడి నేల',
      'soil_wet': 'తడి నేల',
      'soil_too_wet': 'చాలా తడి నేల',
      'crop_stage':
          'పంట {stage} దశలో ఉంది (విత్తిన {days} రోజులు), తేమ {moisture}.',
      'crop_stage_no_days':
          'పంట {stage} దశలో ఉంది, తేమ {moisture}.',
      'suggestions_intro': 'సిఫార్సు చేసిన సూచనలు:',
      'suggestion_item': '{title}. {detail}',
    },
    'kn': {
      'intro': 'ನೀವು ಆಯ್ಕೆ ಮಾಡಿದ ಹೊಲ {field}. ಇಲ್ಲಿ {crop} ಬೆಳೆ ಇದೆ; ವಿಸ್ತೀರ್ಣ {area}.',
      'health': 'ಪ್ರಸ್ತುತ ಬೆಳೆ ಆರೋಗ್ಯ ಅಂಕ 100ರಲ್ಲಿ {score}.',
      'counts': '{water} ಪ್ರದೇಶಗಳಿಗೆ ನೀರು ಅಗತ್ಯವಿದೆ; {spray} ಪ್ರದೇಶಗಳಲ್ಲಿ ಕೀಟಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.',
      'zone': '{name}: ಅಂದಾಜು ತೇವಾಂಶ {moisture} ಪ್ರತಿಶತ. {status}',
      'overall': 'ಒಟ್ಟಿನಲ್ಲಿ ಮಣ್ಣಿನ ಸ್ಥಿತಿ {soil}. ಕ್ರಮ ಕೈಗೊಳ್ಳುವ ಮೊದಲು ಸೂಚಿಸಿದ ಪ್ರದೇಶಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.',
      'water': 'ತೇವಾಂಶ ಕಡಿಮೆಯಿದೆ; ನೀರಾವರಿಯನ್ನು ಪರಿಶೀಲಿಸಿ.',
      'spray': 'ಕೀಟಗಳು ಅಥವಾ ಎಲೆ ಒತ್ತಡವಿದೆಯೇ ಎಂದು ಈ ಪ್ರದೇಶವನ್ನು ಪರಿಶೀಲಿಸಿ.',
      'drain': 'ಮಣ್ಣು ತುಂಬಾ ಒದ್ದೆಯಾಗಿದೆ; ನೀರು ಹರಿಯುವ ವ್ಯವಸ್ಥೆಯನ್ನು ಪರಿಶೀಲಿಸಿ.',
      'watch': 'ಈ ಪ್ರದೇಶವನ್ನು ಗಮನಿಸಿ ನೀರಾವರಿ ಅಗತ್ಯವಿದೆಯೇ ಪರಿಶೀಲಿಸಿ.',
      'ok': 'ಪ್ರಸ್ತುತ ಸ್ಥಿತಿ ಚೆನ್ನಾಗಿದೆ.',
      'north_zone': 'ಉತ್ತರ ಪ್ರದೇಶ',
      'east_zone': 'ಪೂರ್ವ ಪ್ರದೇಶ',
      'south_zone': 'ದಕ್ಷಿಣ ಪ್ರದೇಶ',
      'west_zone': 'ಪಶ್ಚಿಮ ಪ್ರದೇಶ',
      'soil_dry': 'ಒಣ ಮಣ್ಣು',
      'soil_slight': 'ಸ್ವಲ್ಪ ತೇವ ಮಣ್ಣು',
      'soil_wet': 'ತೇವ ಮಣ್ಣು',
      'soil_too_wet': 'ಅತಿಯಾಗಿ ತೇವವಾದ ಮಣ್ಣು',
      'crop_stage':
          'ಬೆಳೆ {stage} ಹಂತದಲ್ಲಿದೆ (ಬಿತ್ತನೆ ಮಾಡಿ {days} ದಿನಗಳು), ತೇವಾಂಶ {moisture}.',
      'crop_stage_no_days':
          'ಬೆಳೆ {stage} ಹಂತದಲ್ಲಿದೆ, ತೇವಾಂಶ {moisture}.',
      'suggestions_intro': 'ಶಿಫಾರಸು ಮಾಡಿದ ಸಲಹೆಗಳು:',
      'suggestion_item': '{title}. {detail}',
    },
  };

  static const Map<String, Map<String, String>> _assistantUiTranslations = {
    'en': {
      'preparing': 'Preparing explanation...',
      'explaining': 'Explaining {field}...',
      'paused': 'Paused',
      'voice_unavailable': 'Voice unavailable',
      'ready': 'Ready',
      'close': 'Close',
      'analyzing': 'Analyzing crop health data for {field}...',
      'pause': 'Pause',
      'resume': 'Resume',
      'stop': 'Stop',
      'retry': 'Retry',
      'explain': 'Explain',
      'ask': 'Ask AgriVyaan AI',
    },
    'hi': {
      'preparing': 'व्याख्या तैयार हो रही है...',
      'explaining': '{field} की व्याख्या हो रही है...',
      'paused': 'रुका हुआ',
      'voice_unavailable': 'आवाज़ उपलब्ध नहीं',
      'ready': 'तैयार',
      'close': 'बंद करें',
      'analyzing': '{field} के फसल स्वास्थ्य डेटा का विश्लेषण हो रहा है...',
      'pause': 'रोकें',
      'resume': 'जारी रखें',
      'stop': 'रोकें',
      'retry': 'फिर प्रयास करें',
      'explain': 'समझाएँ',
      'ask': 'AgriVyaan AI से पूछें',
    },
    'mr': {
      'preparing': 'स्पष्टीकरण तयार होत आहे...',
      'explaining': '{field} चे स्पष्टीकरण दिले जात आहे...',
      'paused': 'थांबवले आहे',
      'voice_unavailable': 'आवाज उपलब्ध नाही',
      'ready': 'तयार',
      'close': 'बंद करा',
      'analyzing': '{field} च्या पीक आरोग्य डेटाचे विश्लेषण होत आहे...',
      'pause': 'थांबवा',
      'resume': 'पुन्हा सुरू करा',
      'stop': 'थांबवा',
      'retry': 'पुन्हा प्रयत्न करा',
      'explain': 'समजावून सांगा',
      'ask': 'AgriVyaan AI ला विचारा',
    },
    'gu': {
      'preparing': 'સમજૂતી તૈયાર થઈ રહી છે...',
      'explaining': '{field} વિશે સમજાવવામાં આવી રહ્યું છે...',
      'paused': 'થોભાવ્યું',
      'voice_unavailable': 'અવાજ ઉપલબ્ધ નથી',
      'ready': 'તૈયાર',
      'close': 'બંધ કરો',
      'analyzing': '{field} ના પાક આરોગ્ય ડેટાનું વિશ્લેષણ થઈ રહ્યું છે...',
      'pause': 'થોભાવો',
      'resume': 'ચાલુ રાખો',
      'stop': 'બંધ કરો',
      'retry': 'ફરી પ્રયાસ કરો',
      'explain': 'સમજાવો',
      'ask': 'AgriVyaan AI ને પૂછો',
    },
    'pa': {
      'preparing': 'ਵਿਆਖਿਆ ਤਿਆਰ ਕੀਤੀ ਜਾ ਰਹੀ ਹੈ...',
      'explaining': '{field} ਬਾਰੇ ਸਮਝਾਇਆ ਜਾ ਰਿਹਾ ਹੈ...',
      'paused': 'ਰੋਕਿਆ ਹੋਇਆ',
      'voice_unavailable': 'ਆਵਾਜ਼ ਉਪਲਬਧ ਨਹੀਂ',
      'ready': 'ਤਿਆਰ',
      'close': 'ਬੰਦ ਕਰੋ',
      'analyzing': '{field} ਦੇ ਫ਼ਸਲ ਸਿਹਤ ਡੇਟਾ ਦਾ ਵਿਸ਼ਲੇਸ਼ਣ ਹੋ ਰਿਹਾ ਹੈ...',
      'pause': 'ਰੋਕੋ',
      'resume': 'ਜਾਰੀ ਰੱਖੋ',
      'stop': 'ਬੰਦ ਕਰੋ',
      'retry': 'ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ',
      'explain': 'ਸਮਝਾਓ',
      'ask': 'AgriVyaan AI ਨੂੰ ਪੁੱਛੋ',
    },
    'ta': {
      'preparing': 'விளக்கம் தயாராகிறது...',
      'explaining': '{field} பற்றிய விளக்கம்...',
      'paused': 'இடைநிறுத்தப்பட்டது',
      'voice_unavailable': 'குரல் கிடைக்கவில்லை',
      'ready': 'தயார்',
      'close': 'மூடு',
      'analyzing': '{field} பயிர் ஆரோக்கியத் தரவு ஆய்வு செய்யப்படுகிறது...',
      'pause': 'இடைநிறுத்து',
      'resume': 'தொடரவும்',
      'stop': 'நிறுத்து',
      'retry': 'மீண்டும் முயற்சி',
      'explain': 'விளக்கவும்',
      'ask': 'AgriVyaan AI-யிடம் கேளுங்கள்',
    },
    'te': {
      'preparing': 'వివరణ సిద్ధమవుతోంది...',
      'explaining': '{field} గురించి వివరిస్తోంది...',
      'paused': 'నిలిపివేయబడింది',
      'voice_unavailable': 'వాయిస్ అందుబాటులో లేదు',
      'ready': 'సిద్ధం',
      'close': 'మూసివేయండి',
      'analyzing': '{field} పంట ఆరోగ్య డేటాను విశ్లేషిస్తోంది...',
      'pause': 'ఆపండి',
      'resume': 'కొనసాగించండి',
      'stop': 'ఆపండి',
      'retry': 'మళ్లీ ప్రయత్నించండి',
      'explain': 'వివరించండి',
      'ask': 'AgriVyaan AIని అడగండి',
    },
    'kn': {
      'preparing': 'ವಿವರಣೆ ಸಿದ್ಧವಾಗುತ್ತಿದೆ...',
      'explaining': '{field} ಬಗ್ಗೆ ವಿವರಿಸಲಾಗುತ್ತಿದೆ...',
      'paused': 'ವಿರಾಮಗೊಳಿಸಲಾಗಿದೆ',
      'voice_unavailable': 'ಧ್ವನಿ ಲಭ್ಯವಿಲ್ಲ',
      'ready': 'ಸಿದ್ಧವಾಗಿದೆ',
      'close': 'ಮುಚ್ಚಿ',
      'analyzing': '{field} ಬೆಳೆ ಆರೋಗ್ಯದ ಮಾಹಿತಿಯನ್ನು ವಿಶ್ಲೇಷಿಸಲಾಗುತ್ತಿದೆ...',
      'pause': 'ವಿರಾಮ',
      'resume': 'ಮುಂದುವರಿಸಿ',
      'stop': 'ನಿಲ್ಲಿಸಿ',
      'retry': 'ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ',
      'explain': 'ವಿವರಿಸಿ',
      'ask': 'AgriVyaan AI ಅನ್ನು ಕೇಳಿ',
    },
  };

  static const List<Map<String, String>> _supportedLanguages = [
    {'code': 'en', 'label': 'English'},
    {'code': 'hi', 'label': 'हिंदी (Hindi)'},
    {'code': 'mr', 'label': 'मराठी (Marathi)'},
    {'code': 'gu', 'label': 'ગુજરાતી (Gujarati)'},
    {'code': 'pa', 'label': 'ਪੰਜਾਬੀ (Punjabi)'},
    {'code': 'ta', 'label': 'தமிழ் (Tamil)'},
    {'code': 'te', 'label': 'తెలుగు (Telugu)'},
    {'code': 'kn', 'label': 'ಕನ್ನಡ (Kannada)'},
  ];

  static const Map<String, Map<String, String>> _screenUiTranslations = {
    'en': {
      'crop_health': 'Crop Health',
      'explain_voice': 'Explain by voice',
      'refresh': 'Refresh',
      'change_language': 'Language',
      'no_crop_added_yet': 'No crop added yet',
      'add_crop_hint': 'Add your crop in the Add Crop tab.',
      'go_to_add_crop': 'Go to Add Crop',
      'current_crop': 'Current crop',
      'no_crop_added': 'No crop added',
      'status_good': 'Good',
      'status_watch': 'Watch',
      'status_action': 'Needs action',
      'area': 'Area',
      'stage': 'Stage',
      'not_set': 'Not set',
      'sowing': 'Sowing',
      'days': 'Days',
      'unknown': 'Unknown',
      'days_value': '{days} days',
      'health': 'Health',
      'moisture': 'Moisture',
      'soil_condition_title': 'Current soil condition',
      'soil_condition_sub':
          'Tap the current field condition. The map and suggestions update automatically.',
      'soil_dry': 'Dry Soil',
      'soil_slight': 'Slight Wet Soil',
      'soil_wet': 'Wet Soil',
      'soil_too_wet': 'Too Wet',
      'selected_crop_map': 'Selected crop map',
      'live_map': 'Live map',
      'map_stable':
          'Only {field} is shown. Field looks stable. Keep monitoring.',
      'map_attention':
          'Only {field} is shown. {water} zone(s) need water, {spray} zone(s) need pest check.',
      'water_now': 'Water now',
      'pest_check': 'Pest/Check',
      'healthy': 'Healthy',
      'too_wet_drain': 'Too wet/drain',
      'zone_ok': 'Condition looks okay. Monitor regularly.',
      'zone_water_low': 'Low moisture. Add water to this zone first.',
      'zone_watch': 'Moisture is dropping. Check irrigation soon.',
      'zone_drain': 'High moisture. Avoid watering this zone.',
      'zone_spray':
          'Warm/wet area. Scout for pest or disease before spraying.',
      'zone_spray_fallback':
          'Scout this zone and consult operator before spray.',
      'zone_water_fallback': 'Water this zone first.',
      'suggestions': 'Suggestions',
      'suggestions_sub':
          'Simple next steps for this crop. Tap speaker to hear explanation.',
      'no_suggestions':
          'No suggestions right now. Add a crop and soil report for better advice.',
      'nearby_stores': 'Nearby Stores',
      'print_report': 'Print Report',
      'suggestions_created': '{count} new suggestion(s) created.',
      'suggestions_updated': 'Suggestions updated.',
      'suggestions_error': 'Could not generate suggestions: {error}',
      'priority_high': 'HIGH',
      'priority_medium': 'MEDIUM',
      'priority_low': 'LOW',
      'sug_water_title': 'Water needed: {zones}',
      'sug_water_detail':
          'Soil condition is {soil}. Irrigate {zones} first and recheck moisture.',
      'sug_spray_title': 'Pest/scout check: {zones}',
      'sug_spray_detail':
          'Check leaves in {zones}. Use operator advice before any spray.',
      'sug_drain_title': 'Drainage needed: {zones}',
      'sug_drain_detail':
          'Too much water in {zones} can harm roots. Pause irrigation and improve drainage.',
      'sug_add_crop_title': 'Add crop for this field',
      'sug_add_crop_detail':
          'Say by voice: "Add {crop} crop in {field}". One active crop is enough.',
      'sug_stage_title': '{crop} stage: {stage}',
      'sug_stage_detail_no_date':
          'Update sowing date for better timing suggestions.',
      'sug_stage_detail_days':
          '{crop} is {days} day(s) since sowing. Check growth and moisture this week.',
      'sug_soil_title': 'Soil report check',
      'sug_soil_detail':
          'Upload soil health card for this field to get NPK/pH based fertilizer guidance.',
    },
    'hi': {
      'crop_health': 'फसल स्वास्थ्य',
      'explain_voice': 'आवाज़ से समझाएँ',
      'refresh': 'ताज़ा करें',
      'change_language': 'भाषा',
      'no_crop_added_yet': 'अभी कोई फसल नहीं जोड़ी गई',
      'add_crop_hint': 'फसल जोड़ें टैब में अपनी फसल जोड़ें।',
      'go_to_add_crop': 'फसल जोड़ें पर जाएँ',
      'current_crop': 'वर्तमान फसल',
      'no_crop_added': 'कोई फसल नहीं',
      'status_good': 'अच्छा',
      'status_watch': 'निगरानी रखें',
      'status_action': 'कार्रवाई जरूरी',
      'area': 'क्षेत्रफल',
      'stage': 'अवस्था',
      'not_set': 'सेट नहीं',
      'sowing': 'बुवाई',
      'days': 'दिन',
      'unknown': 'अज्ञात',
      'days_value': '{days} दिन',
      'health': 'स्वास्थ्य',
      'moisture': 'नमी',
      'soil_condition_title': 'मिट्टी की वर्तमान स्थिति',
      'soil_condition_sub':
          'खेत की वर्तमान स्थिति चुनें। नक्शा और सुझाव अपने आप अपडेट हो जाएंगे।',
      'soil_dry': 'सूखी मिट्टी',
      'soil_slight': 'थोड़ी नम मिट्टी',
      'soil_wet': 'गीली मिट्टी',
      'soil_too_wet': 'बहुत गीली मिट्टी',
      'selected_crop_map': 'चुने हुए खेत का नक्शा',
      'live_map': 'लाइव नक्शा',
      'map_stable': 'केवल {field} दिखाया गया है। खेत स्थिर है। निगरानी रखें।',
      'map_attention':
          'केवल {field} दिखाया गया है। {water} क्षेत्र में पानी चाहिए, {spray} क्षेत्र में कीट जाँच करें।',
      'water_now': 'अभी सिंचाई करें',
      'pest_check': 'कीट/जाँच',
      'healthy': 'स्वस्थ',
      'too_wet_drain': 'बहुत गीला/निकासी',
      'zone_ok': 'स्थिति ठीक लग रही है। नियमित निगरानी करें।',
      'zone_water_low': 'नमी कम है। पहले इस क्षेत्र में पानी दें।',
      'zone_watch': 'नमी घट रही है। जल्द सिंचाई की जाँच करें।',
      'zone_drain': 'नमी अधिक है। इस क्षेत्र में पानी न दें।',
      'zone_spray':
          'गर्म/नम क्षेत्र। छिड़काव से पहले कीट या रोग की जाँच करें।',
      'zone_spray_fallback':
          'इस क्षेत्र की जाँच करें और छिड़काव से पहले ऑपरेटर से सलाह लें।',
      'zone_water_fallback': 'पहले इस क्षेत्र में पानी दें।',
      'suggestions': 'सुझाव',
      'suggestions_sub':
          'इस फसल के लिए आसान अगले कदम। व्याख्या सुनने के लिए स्पीकर दबाएँ।',
      'no_suggestions':
          'अभी कोई सुझाव नहीं। बेहतर सलाह के लिए फसल और मिट्टी रिपोर्ट जोड़ें।',
      'nearby_stores': 'नज़दीकी दुकानें',
      'print_report': 'रिपोर्ट प्रिंट करें',
      'suggestions_created': '{count} नए सुझाव बनाए गए।',
      'suggestions_updated': 'सुझाव अपडेट किए गए।',
      'suggestions_error': 'सुझाव नहीं बन सके: {error}',
      'priority_high': 'उच्च',
      'priority_medium': 'मध्यम',
      'priority_low': 'कम',
      'sug_water_title': 'सिंचाई आवश्यक: {zones}',
      'sug_water_detail':
          'मिट्टी की स्थिति {soil} है। पहले {zones} में सिंचाई करें और नमी दोबारा जाँचें।',
      'sug_spray_title': 'कीट/निरीक्षण जाँच: {zones}',
      'sug_spray_detail':
          '{zones} में पत्तियों की जाँच करें। किसी भी छिड़काव से पहले ऑपरेटर की सलाह लें।',
      'sug_drain_title': 'जल निकासी आवश्यक: {zones}',
      'sug_drain_detail':
          '{zones} में अधिक पानी जड़ों को नुकसान पहुँचा सकता है। सिंचाई रोकें और जल निकासी सुधारें।',
      'sug_add_crop_title': 'इस खेत के लिए फसल जोड़ें',
      'sug_add_crop_detail':
          'बोलकर कहें: "{field} में {crop} फसल जोड़ें"। एक सक्रिय फसल पर्याप्त है।',
      'sug_stage_title': '{crop} अवस्था: {stage}',
      'sug_stage_detail_no_date':
          'बेहतर समय सुझावों के लिए बुवाई की तारीख अपडेट करें।',
      'sug_stage_detail_days':
          '{crop} की बुवाई को {days} दिन हो गए हैं। इस सप्ताह वृद्धि और नमी की जाँच करें।',
      'sug_soil_title': 'मिट्टी रिपोर्ट जाँच',
      'sug_soil_detail':
          'NPK/pH आधारित उर्वरक सलाह के लिए इस खेत का मृदा स्वास्थ्य कार्ड अपलोड करें।',
    },
    'mr': {
      'crop_health': 'पीक आरोग्य',
      'explain_voice': 'आवाजाने समजावून सांगा',
      'refresh': 'रिफ्रेश करा',
      'change_language': 'भाषा',
      'no_crop_added_yet': 'अद्याप कोणतेही पीक जोडलेले नाही',
      'add_crop_hint': 'पीक जोडा टॅबमध्ये तुमचे पीक जोडा.',
      'go_to_add_crop': 'पीक जोडा वर जा',
      'current_crop': 'सध्याचे पीक',
      'no_crop_added': 'पीक जोडलेले नाही',
      'status_good': 'चांगले',
      'status_watch': 'लक्ष ठेवा',
      'status_action': 'कृती आवश्यक',
      'area': 'क्षेत्रफळ',
      'stage': 'अवस्था',
      'not_set': 'सेट नाही',
      'sowing': 'पेरणी',
      'days': 'दिवस',
      'unknown': 'अज्ञात',
      'days_value': '{days} दिवस',
      'health': 'आरोग्य',
      'moisture': 'ओलावा',
      'soil_condition_title': 'सध्याची मातीची स्थिती',
      'soil_condition_sub':
          'शेताची सध्याची स्थिती निवडा. नकाशा आणि सूचना आपोआप अपडेट होतील.',
      'soil_dry': 'कोरडी माती',
      'soil_slight': 'थोडी ओली माती',
      'soil_wet': 'ओली माती',
      'soil_too_wet': 'अतिशय ओली माती',
      'selected_crop_map': 'निवडलेल्या पिकाचा नकाशा',
      'live_map': 'लाइव्ह नकाशा',
      'map_stable': 'फक्त {field} दाखवले आहे. शेत स्थिर आहे. लक्ष ठेवा.',
      'map_attention':
          'फक्त {field} दाखवले आहे. {water} क्षेत्राला पाणी हवे, {spray} क्षेत्रात कीड तपासणी करा.',
      'water_now': 'लगेच पाणी द्या',
      'pest_check': 'कीड/तपासणी',
      'healthy': 'निरोगी',
      'too_wet_drain': 'खूप ओले/निचरा',
      'zone_ok': 'स्थिती ठीक दिसत आहे. नियमित लक्ष ठेवा.',
      'zone_water_low': 'ओलावा कमी आहे. प्रथम या क्षेत्राला पाणी द्या.',
      'zone_watch': 'ओलावा कमी होत आहे. लवकरच सिंचन तपासा.',
      'zone_drain': 'ओलावा जास्त आहे. या क्षेत्रात पाणी देणे टाळा.',
      'zone_spray':
          'उबदार/ओलसर क्षेत्र. फवारणीपूर्वी कीड किंवा रोगाची तपासणी करा.',
      'zone_spray_fallback':
          'या क्षेत्राची तपासणी करा आणि फवारणीपूर्वी ऑपरेटरचा सल्ला घ्या.',
      'zone_water_fallback': 'प्रथम या क्षेत्राला पाणी द्या.',
      'suggestions': 'सूचना',
      'suggestions_sub':
          'या पिकासाठी सोपे पुढील टप्पे. स्पष्टीकरण ऐकण्यासाठी स्पीकर दाबा.',
      'no_suggestions':
          'सध्या कोणत्याही सूचना नाहीत. चांगल्या सल्ल्यासाठी पीक आणि माती अहवाल जोडा.',
      'nearby_stores': 'जवळची दुकाने',
      'print_report': 'अहवाल प्रिंट करा',
      'suggestions_created': '{count} नवीन सूचना तयार केल्या.',
      'suggestions_updated': 'सूचना अपडेट केल्या.',
      'suggestions_error': 'सूचना तयार करता आल्या नाहीत: {error}',
      'priority_high': 'उच्च',
      'priority_medium': 'मध्यम',
      'priority_low': 'कमी',
      'sug_water_title': 'पाणी आवश्यक: {zones}',
      'sug_water_detail':
          'मातीची स्थिती {soil} आहे. प्रथम {zones} मध्ये सिंचन करा आणि ओलावा पुन्हा तपासा.',
      'sug_spray_title': 'कीड/पाहणी तपासणी: {zones}',
      'sug_spray_detail':
          '{zones} मधील पाने तपासा. फवारणीपूर्वी ऑपरेटरचा सल्ला घ्या.',
      'sug_drain_title': 'निचरा आवश्यक: {zones}',
      'sug_drain_detail':
          '{zones} मधील जास्त पाण्यामुळे मुळांना इजा होऊ शकते. सिंचन थांबवा आणि निचरा सुधारा.',
      'sug_add_crop_title': 'या शेतासाठी पीक जोडा',
      'sug_add_crop_detail':
          'आवाजाने सांगा: "{field} मध्ये {crop} पीक जोडा". एक सक्रिय पीक पुरेसे आहे.',
      'sug_stage_title': '{crop} अवस्था: {stage}',
      'sug_stage_detail_no_date':
          'अचूक वेळेच्या सूचनांसाठी पेरणीची तारीख अपडेट करा.',
      'sug_stage_detail_days':
          '{crop} पेरणीला {days} दिवस झाले आहेत. या आठवड्यात वाढ आणि ओलावा तपासा.',
      'sug_soil_title': 'माती अहवाल तपासणी',
      'sug_soil_detail':
          'NPK/pH आधारित खत मार्गदर्शनासाठी या शेताचे मृदा आरोग्य कार्ड अपलोड करा.',
    },
    'gu': {
      'crop_health': 'પાક આરોગ્ય',
      'explain_voice': 'અવાજથી સમજાવો',
      'refresh': 'તાજું કરો',
      'change_language': 'ભાષા',
      'no_crop_added_yet': 'હજુ સુધી કોઈ પાક ઉમેર્યો નથી',
      'add_crop_hint': 'પાક ઉમેરો ટૅબમાં તમારો પાક ઉમેરો.',
      'go_to_add_crop': 'પાક ઉમેરો પર જાઓ',
      'current_crop': 'વર્તમાન પાક',
      'no_crop_added': 'કોઈ પાક ઉમેર્યો નથી',
      'status_good': 'સારું',
      'status_watch': 'ધ્યાન રાખો',
      'status_action': 'પગલું જરૂરી',
      'area': 'વિસ્તાર',
      'stage': 'અવસ્થા',
      'not_set': 'સેટ નથી',
      'sowing': 'વાવણી',
      'days': 'દિવસ',
      'unknown': 'અજ્ઞાત',
      'days_value': '{days} દિવસ',
      'health': 'આરોગ્ય',
      'moisture': 'ભેજ',
      'soil_condition_title': 'વર્તમાન જમીનની સ્થિતિ',
      'soil_condition_sub':
          'ખેતરની વર્તમાન સ્થિતિ પસંદ કરો. નકશો અને સૂચનો આપમેળે અપડેટ થશે.',
      'soil_dry': 'સૂકી જમીન',
      'soil_slight': 'થોડી ભીની જમીન',
      'soil_wet': 'ભીની જમીન',
      'soil_too_wet': 'વધુ પડતી ભીની જમીન',
      'selected_crop_map': 'પસંદ કરેલ પાકનો નકશો',
      'live_map': 'લાઇવ નકશો',
      'map_stable': 'ફક્ત {field} બતાવેલ છે. ખેતર સ્થિર છે. દેખરેખ રાખો.',
      'map_attention':
          'ફક્ત {field} બતાવેલ છે. {water} વિસ્તારમાં પાણી જોઈએ, {spray} વિસ્તારમાં જીવાત તપાસો.',
      'water_now': 'હવે પાણી આપો',
      'pest_check': 'જીવાત/તપાસ',
      'healthy': 'તંદુરસ્ત',
      'too_wet_drain': 'વધુ ભીનું/નિકાસ',
      'zone_ok': 'સ્થિતિ સારી લાગે છે. નિયમિત દેખરેખ રાખો.',
      'zone_water_low': 'ભેજ ઓછો છે. પહેલા આ વિસ્તારમાં પાણી આપો.',
      'zone_watch': 'ભેજ ઘટી રહ્યો છે. ટૂંક સમયમાં સિંચાઈ તપાસો.',
      'zone_drain': 'ભેજ વધુ છે. આ વિસ્તારમાં પાણી આપવાનું ટાળો.',
      'zone_spray':
          'ગરમ/ભેજવાળો વિસ્તાર. છંટકાવ પહેલાં જીવાત કે રોગ તપાસો.',
      'zone_spray_fallback':
          'આ વિસ્તાર તપાસો અને છંટકાવ પહેલાં ઓપરેટરની સલાહ લો.',
      'zone_water_fallback': 'પહેલા આ વિસ્તારમાં પાણી આપો.',
      'suggestions': 'સૂચનો',
      'suggestions_sub':
          'આ પાક માટે સરળ આગળનાં પગલાં. સમજૂતી સાંભળવા સ્પીકર દબાવો.',
      'no_suggestions':
          'હાલમાં કોઈ સૂચનો નથી. વધુ સારી સલાહ માટે પાક અને જમીન રિપોર્ટ ઉમેરો.',
      'nearby_stores': 'નજીકની દુકાનો',
      'print_report': 'રિપોર્ટ પ્રિન્ટ કરો',
      'suggestions_created': '{count} નવાં સૂચનો બન્યાં.',
      'suggestions_updated': 'સૂચનો અપડેટ થયાં.',
      'suggestions_error': 'સૂચનો બની શક્યા નહીં: {error}',
      'priority_high': 'ઉચ્ચ',
      'priority_medium': 'મધ્યમ',
      'priority_low': 'ઓછું',
      'sug_water_title': 'પાણી જરૂરી: {zones}',
      'sug_water_detail':
          'જમીનની સ્થિતિ {soil} છે. પહેલા {zones} માં સિંચાઈ કરો અને ભેજ ફરી તપાસો.',
      'sug_spray_title': 'જીવાત/તપાસ: {zones}',
      'sug_spray_detail':
          '{zones} માં પાંદડાં તપાસો. કોઈપણ છંટકાવ પહેલાં ઓપરેટરની સલાહ લો.',
      'sug_drain_title': 'નિકાસ જરૂરી: {zones}',
      'sug_drain_detail':
          '{zones} માં વધુ પાણી મૂળને નુકસાન કરી શકે છે. સિંચાઈ રોકો અને નિકાસ સુધારો.',
      'sug_add_crop_title': 'આ ખેતર માટે પાક ઉમેરો',
      'sug_add_crop_detail':
          'બોલીને કહો: "{field} માં {crop} પાક ઉમેરો". એક સક્રિય પાક પૂરતો છે.',
      'sug_stage_title': '{crop} અવસ્થા: {stage}',
      'sug_stage_detail_no_date':
          'વધુ સારાં સમય સૂચનો માટે વાવણીની તારીખ અપડેટ કરો.',
      'sug_stage_detail_days':
          '{crop} ની વાવણીને {days} દિવસ થયા છે. આ અઠવાડિયે વૃદ્ધિ અને ભેજ તપાસો.',
      'sug_soil_title': 'જમીન રિપોર્ટ તપાસ',
      'sug_soil_detail':
          'NPK/pH આધારિત ખાતર માર્ગદર્શન માટે આ ખેતરનું સોઇલ હેલ્થ કાર્ડ અપલોડ કરો.',
    },
    'pa': {
      'crop_health': 'ਫ਼ਸਲ ਸਿਹਤ',
      'explain_voice': 'ਆਵਾਜ਼ ਰਾਹੀਂ ਸਮਝਾਓ',
      'refresh': 'ਤਾਜ਼ਾ ਕਰੋ',
      'change_language': 'ਭਾਸ਼ਾ',
      'no_crop_added_yet': 'ਅਜੇ ਕੋਈ ਫ਼ਸਲ ਨਹੀਂ ਜੋੜੀ ਗਈ',
      'add_crop_hint': 'ਫ਼ਸਲ ਜੋੜੋ ਟੈਬ ਵਿੱਚ ਆਪਣੀ ਫ਼ਸਲ ਜੋੜੋ।',
      'go_to_add_crop': 'ਫ਼ਸਲ ਜੋੜੋ ਤੇ ਜਾਓ',
      'current_crop': 'ਮੌਜੂਦਾ ਫ਼ਸਲ',
      'no_crop_added': 'ਕੋਈ ਫ਼ਸਲ ਨਹੀਂ',
      'status_good': 'ਵਧੀਆ',
      'status_watch': 'ਨਜ਼ਰ ਰੱਖੋ',
      'status_action': 'ਕਾਰਵਾਈ ਲੋੜੀਂਦੀ',
      'area': 'ਰਕਬਾ',
      'stage': 'ਅਵਸਥਾ',
      'not_set': 'ਸੈੱਟ ਨਹੀਂ',
      'sowing': 'ਬਿਜਾਈ',
      'days': 'ਦਿਨ',
      'unknown': 'ਅਣਜਾਣ',
      'days_value': '{days} ਦਿਨ',
      'health': 'ਸਿਹਤ',
      'moisture': 'ਨਮੀ',
      'soil_condition_title': 'ਮਿੱਟੀ ਦੀ ਮੌਜੂਦਾ ਹਾਲਤ',
      'soil_condition_sub':
          'ਖੇਤ ਦੀ ਮੌਜੂਦਾ ਹਾਲਤ ਚੁਣੋ। ਨਕਸ਼ਾ ਅਤੇ ਸੁਝਾਅ ਆਪਣੇ ਆਪ ਅਪਡੇਟ ਹੋਣਗੇ।',
      'soil_dry': 'ਸੁੱਕੀ ਮਿੱਟੀ',
      'soil_slight': 'ਹਲਕੀ ਗਿੱਲੀ ਮਿੱਟੀ',
      'soil_wet': 'ਗਿੱਲੀ ਮਿੱਟੀ',
      'soil_too_wet': 'ਬਹੁਤ ਜ਼ਿਆਦਾ ਗਿੱਲੀ ਮਿੱਟੀ',
      'selected_crop_map': 'ਚੁਣੀ ਫ਼ਸਲ ਦਾ ਨਕਸ਼ਾ',
      'live_map': 'ਲਾਈਵ ਨਕਸ਼ਾ',
      'map_stable': 'ਸਿਰਫ਼ {field} ਦਿਖਾਇਆ ਗਿਆ ਹੈ। ਖੇਤ ਸਥਿਰ ਹੈ। ਨਜ਼ਰ ਰੱਖੋ।',
      'map_attention':
          'ਸਿਰਫ਼ {field} ਦਿਖਾਇਆ ਗਿਆ ਹੈ। {water} ਖੇਤਰ ਨੂੰ ਪਾਣੀ ਚਾਹੀਦਾ, {spray} ਖੇਤਰ ਵਿੱਚ ਕੀੜੇ ਜਾਂਚੋ।',
      'water_now': 'ਹੁਣੇ ਪਾਣੀ ਦਿਓ',
      'pest_check': 'ਕੀੜੇ/ਜਾਂਚ',
      'healthy': 'ਸਿਹਤਮੰਦ',
      'too_wet_drain': 'ਬਹੁਤ ਗਿੱਲਾ/ਨਿਕਾਸ',
      'zone_ok': 'ਹਾਲਤ ਠੀਕ ਲੱਗਦੀ ਹੈ। ਨਿਯਮਿਤ ਨਜ਼ਰ ਰੱਖੋ।',
      'zone_water_low': 'ਨਮੀ ਘੱਟ ਹੈ। ਪਹਿਲਾਂ ਇਸ ਖੇਤਰ ਨੂੰ ਪਾਣੀ ਦਿਓ।',
      'zone_watch': 'ਨਮੀ ਘਟ ਰਹੀ ਹੈ। ਜਲਦੀ ਸਿੰਚਾਈ ਦੀ ਜਾਂਚ ਕਰੋ।',
      'zone_drain': 'ਨਮੀ ਵੱਧ ਹੈ। ਇਸ ਖੇਤਰ ਨੂੰ ਪਾਣੀ ਦੇਣ ਤੋਂ ਬਚੋ।',
      'zone_spray':
          'ਗਰਮ/ਗਿੱਲਾ ਖੇਤਰ। ਛਿੜਕਾਅ ਤੋਂ ਪਹਿਲਾਂ ਕੀੜਿਆਂ ਜਾਂ ਬਿਮਾਰੀ ਦੀ ਜਾਂਚ ਕਰੋ।',
      'zone_spray_fallback':
          'ਇਸ ਖੇਤਰ ਦੀ ਜਾਂਚ ਕਰੋ ਅਤੇ ਛਿੜਕਾਅ ਤੋਂ ਪਹਿਲਾਂ ਓਪਰੇਟਰ ਦੀ ਸਲਾਹ ਲਓ।',
      'zone_water_fallback': 'ਪਹਿਲਾਂ ਇਸ ਖੇਤਰ ਨੂੰ ਪਾਣੀ ਦਿਓ।',
      'suggestions': 'ਸੁਝਾਅ',
      'suggestions_sub':
          'ਇਸ ਫ਼ਸਲ ਲਈ ਸਧਾਰਨ ਅਗਲੇ ਕਦਮ। ਵਿਆਖਿਆ ਸੁਣਨ ਲਈ ਸਪੀਕਰ ਦਬਾਓ।',
      'no_suggestions':
          'ਇਸ ਵੇਲੇ ਕੋਈ ਸੁਝਾਅ ਨਹੀਂ। ਬਿਹਤਰ ਸਲਾਹ ਲਈ ਫ਼ਸਲ ਅਤੇ ਮਿੱਟੀ ਰਿਪੋਰਟ ਜੋੜੋ।',
      'nearby_stores': 'ਨੇੜਲੀਆਂ ਦੁਕਾਨਾਂ',
      'print_report': 'ਰਿਪੋਰਟ ਪ੍ਰਿੰਟ ਕਰੋ',
      'suggestions_created': '{count} ਨਵੇਂ ਸੁਝਾਅ ਬਣੇ।',
      'suggestions_updated': 'ਸੁਝਾਅ ਅਪਡੇਟ ਹੋਏ।',
      'suggestions_error': 'ਸੁਝਾਅ ਨਹੀਂ ਬਣ ਸਕੇ: {error}',
      'priority_high': 'ਉੱਚ',
      'priority_medium': 'ਦਰਮਿਆਨਾ',
      'priority_low': 'ਘੱਟ',
      'sug_water_title': 'ਪਾਣੀ ਦੀ ਲੋੜ: {zones}',
      'sug_water_detail':
          'ਮਿੱਟੀ ਦੀ ਹਾਲਤ {soil} ਹੈ। ਪਹਿਲਾਂ {zones} ਵਿੱਚ ਸਿੰਚਾਈ ਕਰੋ ਅਤੇ ਨਮੀ ਦੁਬਾਰਾ ਜਾਂਚੋ।',
      'sug_spray_title': 'ਕੀੜੇ/ਨਿਰੀਖਣ ਜਾਂਚ: {zones}',
      'sug_spray_detail':
          '{zones} ਵਿੱਚ ਪੱਤਿਆਂ ਦੀ ਜਾਂਚ ਕਰੋ। ਕਿਸੇ ਵੀ ਛਿੜਕਾਅ ਤੋਂ ਪਹਿਲਾਂ ਓਪਰੇਟਰ ਦੀ ਸਲਾਹ ਲਓ।',
      'sug_drain_title': 'ਨਿਕਾਸ ਦੀ ਲੋੜ: {zones}',
      'sug_drain_detail':
          '{zones} ਵਿੱਚ ਜ਼ਿਆਦਾ ਪਾਣੀ ਜੜ੍ਹਾਂ ਨੂੰ ਨੁਕਸਾਨ ਪਹੁੰਚਾ ਸਕਦਾ ਹੈ। ਸਿੰਚਾਈ ਰੋਕੋ ਅਤੇ ਨਿਕਾਸ ਸੁਧਾਰੋ।',
      'sug_add_crop_title': 'ਇਸ ਖੇਤ ਲਈ ਫ਼ਸਲ ਜੋੜੋ',
      'sug_add_crop_detail':
          'ਬੋਲ ਕੇ ਕਹੋ: "{field} ਵਿੱਚ {crop} ਫ਼ਸਲ ਜੋੜੋ"। ਇੱਕ ਸਰਗਰਮ ਫ਼ਸਲ ਕਾਫ਼ੀ ਹੈ।',
      'sug_stage_title': '{crop} ਅਵਸਥਾ: {stage}',
      'sug_stage_detail_no_date':
          'ਬਿਹਤਰ ਸਮੇਂ ਦੇ ਸੁਝਾਵਾਂ ਲਈ ਬਿਜਾਈ ਦੀ ਤਾਰੀਖ਼ ਅਪਡੇਟ ਕਰੋ।',
      'sug_stage_detail_days':
          '{crop} ਦੀ ਬਿਜਾਈ ਨੂੰ {days} ਦਿਨ ਹੋ ਗਏ ਹਨ। ਇਸ ਹਫ਼ਤੇ ਵਾਧਾ ਅਤੇ ਨਮੀ ਜਾਂਚੋ।',
      'sug_soil_title': 'ਮਿੱਟੀ ਰਿਪੋਰਟ ਜਾਂਚ',
      'sug_soil_detail':
          'NPK/pH ਆਧਾਰਿਤ ਖਾਦ ਸਲਾਹ ਲਈ ਇਸ ਖੇਤ ਦਾ ਮਿੱਟੀ ਸਿਹਤ ਕਾਰਡ ਅਪਲੋਡ ਕਰੋ।',
    },
    'ta': {
      'crop_health': 'பயிர் ஆரோக்கியம்',
      'explain_voice': 'குரலில் விளக்கவும்',
      'refresh': 'புதுப்பிக்கவும்',
      'change_language': 'மொழி',
      'no_crop_added_yet': 'இன்னும் பயிர் சேர்க்கப்படவில்லை',
      'add_crop_hint': 'பயிர் சேர் தாவலில் உங்கள் பயிரைச் சேர்க்கவும்.',
      'go_to_add_crop': 'பயிர் சேர் பகுதிக்குச் செல்லவும்',
      'current_crop': 'தற்போதைய பயிர்',
      'no_crop_added': 'பயிர் சேர்க்கப்படவில்லை',
      'status_good': 'நல்லது',
      'status_watch': 'கவனிக்கவும்',
      'status_action': 'நடவடிக்கை தேவை',
      'area': 'பரப்பளவு',
      'stage': 'நிலை',
      'not_set': 'அமைக்கப்படவில்லை',
      'sowing': 'விதைப்பு',
      'days': 'நாட்கள்',
      'unknown': 'தெரியவில்லை',
      'days_value': '{days} நாட்கள்',
      'health': 'ஆரோக்கியம்',
      'moisture': 'ஈரப்பதம்',
      'soil_condition_title': 'தற்போதைய மண் நிலை',
      'soil_condition_sub':
          'வயலின் தற்போதைய நிலையைத் தட்டவும். வரைபடமும் பரிந்துரைகளும் தானாகப் புதுப்பிக்கப்படும்.',
      'soil_dry': 'வறண்ட மண்',
      'soil_slight': 'சற்றே ஈரமான மண்',
      'soil_wet': 'ஈரமான மண்',
      'soil_too_wet': 'மிகவும் ஈரமான மண்',
      'selected_crop_map': 'தேர்ந்தெடுக்கப்பட்ட பயிர் வரைபடம்',
      'live_map': 'நேரடி வரைபடம்',
      'map_stable':
          '{field} மட்டுமே காட்டப்படுகிறது. வயல் நிலையாக உள்ளது. கண்காணிக்கவும்.',
      'map_attention':
          '{field} மட்டுமே காட்டப்படுகிறது. {water} பகுதிக்கு நீர் தேவை, {spray} பகுதியில் பூச்சி சோதனை தேவை.',
      'water_now': 'உடனே நீர்ப்பாசனம்',
      'pest_check': 'பூச்சி/சோதனை',
      'healthy': 'ஆரோக்கியமானது',
      'too_wet_drain': 'அதிக ஈரம்/வடிகால்',
      'zone_ok': 'நிலை நன்றாக உள்ளது. தொடர்ந்து கண்காணிக்கவும்.',
      'zone_water_low': 'ஈரப்பதம் குறைவு. முதலில் இந்தப் பகுதிக்கு நீர் பாய்ச்சவும்.',
      'zone_watch': 'ஈரப்பதம் குறைகிறது. விரைவில் நீர்ப்பாசனத்தைச் சரிபார்க்கவும்.',
      'zone_drain': 'அதிக ஈரப்பதம். இந்தப் பகுதியில் நீர் பாய்ச்சுவதைத் தவிர்க்கவும்.',
      'zone_spray':
          'வெப்பமான/ஈரமான பகுதி. தெளிப்பதற்கு முன் பூச்சி அல்லது நோயைச் சரிபார்க்கவும்.',
      'zone_spray_fallback':
          'இந்தப் பகுதியைச் சரிபார்த்து, தெளிப்பதற்கு முன் ஆபரேட்டரிடம் ஆலோசிக்கவும்.',
      'zone_water_fallback': 'முதலில் இந்தப் பகுதிக்கு நீர் பாய்ச்சவும்.',
      'suggestions': 'பரிந்துரைகள்',
      'suggestions_sub':
          'இந்தப் பயிருக்கான எளிய அடுத்த படிகள். விளக்கம் கேட்க ஸ்பீக்கரைத் தட்டவும்.',
      'no_suggestions':
          'தற்போது பரிந்துரைகள் இல்லை. சிறந்த ஆலோசனைக்கு பயிர் மற்றும் மண் அறிக்கையைச் சேர்க்கவும்.',
      'nearby_stores': 'அருகிலுள்ள கடைகள்',
      'print_report': 'அறிக்கை அச்சிடு',
      'suggestions_created': '{count} புதிய பரிந்துரைகள் உருவாக்கப்பட்டன.',
      'suggestions_updated': 'பரிந்துரைகள் புதுப்பிக்கப்பட்டன.',
      'suggestions_error': 'பரிந்துரைகளை உருவாக்க முடியவில்லை: {error}',
      'priority_high': 'உயர்',
      'priority_medium': 'நடுத்தர',
      'priority_low': 'குறைந்த',
      'sug_water_title': 'நீர்ப்பாசனம் தேவை: {zones}',
      'sug_water_detail':
          'மண் நிலை {soil}. முதலில் {zones} பகுதியில் நீர் பாய்ச்சி ஈரப்பதத்தை மீண்டும் சரிபார்க்கவும்.',
      'sug_spray_title': 'பூச்சி/கள ஆய்வு: {zones}',
      'sug_spray_detail':
          '{zones} இலைகளைச் சரிபார்க்கவும். தெளிப்பதற்கு முன் ஆபரேட்டர் ஆலோசனை பெறவும்.',
      'sug_drain_title': 'வடிகால் தேவை: {zones}',
      'sug_drain_detail':
          '{zones} பகுதியில் அதிக நீர் வேர்களைப் பாதிக்கலாம். நீர்ப்பாசனத்தை நிறுத்தி வடிகாலை மேம்படுத்தவும்.',
      'sug_add_crop_title': 'இந்த வயலுக்குப் பயிர் சேர்க்கவும்',
      'sug_add_crop_detail':
          'குரலில் சொல்லுங்கள்: "{field} வயலில் {crop} பயிர் சேர்". ஒரு செயலில் உள்ள பயிர் போதும்.',
      'sug_stage_title': '{crop} நிலை: {stage}',
      'sug_stage_detail_no_date':
          'சிறந்த நேரப் பரிந்துரைகளுக்கு விதைப்புத் தேதியைப் புதுப்பிக்கவும்.',
      'sug_stage_detail_days':
          '{crop} விதைத்து {days} நாட்கள் ஆகின்றன. இந்த வாரம் வளர்ச்சியையும் ஈரப்பதத்தையும் சரிபார்க்கவும்.',
      'sug_soil_title': 'மண் அறிக்கை சோதனை',
      'sug_soil_detail':
          'NPK/pH அடிப்படையிலான உர வழிகாட்டுதலுக்கு மண் வள அட்டையைப் பதிவேற்றவும்.',
    },
    'te': {
      'crop_health': 'పంట ఆరోగ్యం',
      'explain_voice': 'వాయిస్‌తో వివరించండి',
      'refresh': 'రిఫ్రెష్',
      'change_language': 'భాష',
      'no_crop_added_yet': 'ఇంకా పంట జోడించలేదు',
      'add_crop_hint': 'పంట జోడించు ట్యాబ్‌లో మీ పంటను జోడించండి.',
      'go_to_add_crop': 'పంట జోడించుకు వెళ్ళండి',
      'current_crop': 'ప్రస్తుత పంట',
      'no_crop_added': 'పంట జోడించలేదు',
      'status_good': 'బాగుంది',
      'status_watch': 'గమనించండి',
      'status_action': 'చర్య అవసరం',
      'area': 'విస్తీర్ణం',
      'stage': 'దశ',
      'not_set': 'సెట్ చేయలేదు',
      'sowing': 'విత్తిన తేదీ',
      'days': 'రోజులు',
      'unknown': 'తెలియదు',
      'days_value': '{days} రోజులు',
      'health': 'ఆరోగ్యం',
      'moisture': 'తేమ',
      'soil_condition_title': 'ప్రస్తుత నేల పరిస్థితి',
      'soil_condition_sub':
          'పొలం ప్రస్తుత పరిస్థితిని ఎంచుకోండి. మ్యాప్ మరియు సూచనలు స్వయంచాలకంగా అప్‌డేట్ అవుతాయి.',
      'soil_dry': 'పొడి నేల',
      'soil_slight': 'కొద్దిగా తడి నేల',
      'soil_wet': 'తడి నేల',
      'soil_too_wet': 'చాలా తడి నేల',
      'selected_crop_map': 'ఎంచుకున్న పంట మ్యాప్',
      'live_map': 'లైవ్ మ్యాప్',
      'map_stable':
          '{field} మాత్రమే చూపబడింది. పొలం స్థిరంగా ఉంది. గమనిస్తూ ఉండండి.',
      'map_attention':
          '{field} మాత్రమే చూపబడింది. {water} ప్రాంతానికి నీరు అవసరం, {spray} ప్రాంతంలో పురుగుల తనిఖీ అవసరం.',
      'water_now': 'ఇప్పుడే నీరు పెట్టండి',
      'pest_check': 'పురుగు/తనిఖీ',
      'healthy': 'ఆరోగ్యకరం',
      'too_wet_drain': 'అధిక తడి/పారుదల',
      'zone_ok': 'పరిస్థితి బాగుంది. క్రమం తప్పకుండా గమనించండి.',
      'zone_water_low': 'తేమ తక్కువగా ఉంది. ముందుగా ఈ ప్రాంతానికి నీరు పెట్టండి.',
      'zone_watch': 'తేమ తగ్గుతోంది. త్వరలో నీటిపారుదలను తనిఖీ చేయండి.',
      'zone_drain': 'తేమ ఎక్కువగా ఉంది. ఈ ప్రాంతానికి నీరు పెట్టకండి.',
      'zone_spray':
          'వెచ్చని/తడి ప్రాంతం. పిచికారీ ముందు పురుగులు లేదా తెగుళ్ళను తనిఖీ చేయండి.',
      'zone_spray_fallback':
          'ఈ ప్రాంతాన్ని తనిఖీ చేసి పిచికారీ ముందు ఆపరేటర్ సలహా తీసుకోండి.',
      'zone_water_fallback': 'ముందుగా ఈ ప్రాంతానికి నీరు పెట్టండి.',
      'suggestions': 'సూచనలు',
      'suggestions_sub':
          'ఈ పంటకు సులభమైన తదుపరి చర్యలు. వివరణ వినడానికి స్పీకర్ నొక్కండి.',
      'no_suggestions':
          'ప్రస్తుతం సూచనలు లేవు. మెరుగైన సలహా కోసం పంట మరియు నేల నివేదికను జోడించండి.',
      'nearby_stores': 'సమీప దుకాణాలు',
      'print_report': 'నివేదిక ప్రింట్',
      'suggestions_created': '{count} కొత్త సూచనలు రూపొందించబడ్డాయి.',
      'suggestions_updated': 'సూచనలు అప్‌డేట్ అయ్యాయి.',
      'suggestions_error': 'సూచనలు రూపొందించలేకపోయాము: {error}',
      'priority_high': 'అధికం',
      'priority_medium': 'మధ్యస్థం',
      'priority_low': 'తక్కువ',
      'sug_water_title': 'నీరు అవసరం: {zones}',
      'sug_water_detail':
          'నేల పరిస్థితి {soil}. ముందుగా {zones} కు నీరు పెట్టి తేమను మళ్లీ తనిఖీ చేయండి.',
      'sug_spray_title': 'పురుగు/పొలం తనిఖీ: {zones}',
      'sug_spray_detail':
          '{zones} లో ఆకులను తనిఖీ చేయండి. పిచికారీ ముందు ఆపరేటర్ సలహా తీసుకోండి.',
      'sug_drain_title': 'నీటి పారుదల అవసరం: {zones}',
      'sug_drain_detail':
          '{zones} లో ఎక్కువ నీరు వేర్లకు హాని చేయవచ్చు. నీటిపారుదలను ఆపి పారుదలను మెరుగుపరచండి.',
      'sug_add_crop_title': 'ఈ పొలానికి పంట జోడించండి',
      'sug_add_crop_detail':
          'వాయిస్‌తో చెప్పండి: "{field} లో {crop} పంట జోడించు". ఒక యాక్టివ్ పంట సరిపోతుంది.',
      'sug_stage_title': '{crop} దశ: {stage}',
      'sug_stage_detail_no_date':
          'మెరుగైన సమయ సూచనల కోసం విత్తిన తేదీని అప్‌డేట్ చేయండి.',
      'sug_stage_detail_days':
          '{crop} విత్తిన {days} రోజులైంది. ఈ వారం పెరుగుదల మరియు తేమను తనిఖీ చేయండి.',
      'sug_soil_title': 'నేల నివేదిక తనిఖీ',
      'sug_soil_detail':
          'NPK/pH ఆధారిత ఎరువుల సలహా కోసం ఈ పొలం యొక్క సాయిల్ హెల్త్ కార్డ్ అప్‌లోడ్ చేయండి.',
    },
    'kn': {
      'crop_health': 'ಬೆಳೆ ಆರೋಗ್ಯ',
      'explain_voice': 'ಧ್ವನಿಯಿಂದ ವಿವರಿಸಿ',
      'refresh': 'ರಿಫ್ರೆಶ್',
      'change_language': 'ಭಾಷೆ',
      'no_crop_added_yet': 'ಇನ್ನೂ ಯಾವುದೇ ಬೆಳೆ ಸೇರಿಸಲಾಗಿಲ್ಲ',
      'add_crop_hint': 'ಬೆಳೆ ಸೇರಿಸಿ ಟ್ಯಾಬ್‌ನಲ್ಲಿ ನಿಮ್ಮ ಬೆಳೆಯನ್ನು ಸೇರಿಸಿ.',
      'go_to_add_crop': 'ಬೆಳೆ ಸೇರಿಸಿ ಗೆ ಹೋಗಿ',
      'current_crop': 'ಪ್ರಸ್ತುತ ಬೆಳೆ',
      'no_crop_added': 'ಬೆಳೆ ಸೇರಿಸಲಾಗಿಲ್ಲ',
      'status_good': 'ಚೆನ್ನಾಗಿದೆ',
      'status_watch': 'ಗಮನಿಸಿ',
      'status_action': 'ಕ್ರಮ ಅಗತ್ಯ',
      'area': 'ವಿಸ್ತೀರ್ಣ',
      'stage': 'ಹಂತ',
      'not_set': 'ಹೊಂದಿಸಿಲ್ಲ',
      'sowing': 'ಬಿತ್ತನೆ',
      'days': 'ದಿನಗಳು',
      'unknown': 'ತಿಳಿದಿಲ್ಲ',
      'days_value': '{days} ದಿನಗಳು',
      'health': 'ಆರೋಗ್ಯ',
      'moisture': 'ತೇವಾಂಶ',
      'soil_condition_title': 'ಪ್ರಸ್ತುತ ಮಣ್ಣಿನ ಸ್ಥಿತಿ',
      'soil_condition_sub':
          'ಹೊಲದ ಪ್ರಸ್ತುತ ಸ್ಥಿತಿಯನ್ನು ಆಯ್ಕೆಮಾಡಿ. ನಕ್ಷೆ ಮತ್ತು ಸಲಹೆಗಳು ಸ್ವಯಂಚಾಲಿತವಾಗಿ ಅಪ್‌ಡೇಟ್ ಆಗುತ್ತವೆ.',
      'soil_dry': 'ಒಣ ಮಣ್ಣು',
      'soil_slight': 'ಸ್ವಲ್ಪ ತೇವ ಮಣ್ಣು',
      'soil_wet': 'ತೇವ ಮಣ್ಣು',
      'soil_too_wet': 'ಅತಿಯಾಗಿ ತೇವವಾದ ಮಣ್ಣು',
      'selected_crop_map': 'ಆಯ್ಕೆ ಮಾಡಿದ ಬೆಳೆ ನಕ್ಷೆ',
      'live_map': 'ಲೈವ್ ನಕ್ಷೆ',
      'map_stable':
          '{field} ಮಾತ್ರ ತೋರಿಸಲಾಗಿದೆ. ಹೊಲ ಸ್ಥಿರವಾಗಿದೆ. ಗಮನಿಸುತ್ತಿರಿ.',
      'map_attention':
          '{field} ಮಾತ್ರ ತೋರಿಸಲಾಗಿದೆ. {water} ಪ್ರದೇಶಕ್ಕೆ ನೀರು ಬೇಕು, {spray} ಪ್ರದೇಶದಲ್ಲಿ ಕೀಟ ಪರಿಶೀಲನೆ ಬೇಕು.',
      'water_now': 'ಈಗ ನೀರು ಕೊಡಿ',
      'pest_check': 'ಕೀಟ/ಪರಿಶೀಲನೆ',
      'healthy': 'ಆರೋಗ್ಯಕರ',
      'too_wet_drain': 'ಅತಿ ತೇವ/ಬಸಿದುಹೋಗುವಿಕೆ',
      'zone_ok': 'ಸ್ಥಿತಿ ಚೆನ್ನಾಗಿದೆ. ನಿಯಮಿತವಾಗಿ ಗಮನಿಸಿ.',
      'zone_water_low': 'ತೇವಾಂಶ ಕಡಿಮೆಯಿದೆ. ಮೊದಲು ಈ ಪ್ರದೇಶಕ್ಕೆ ನೀರು ಕೊಡಿ.',
      'zone_watch': 'ತೇವಾಂಶ ಕಡಿಮೆಯಾಗುತ್ತಿದೆ. ಶೀಘ್ರದಲ್ಲಿ ನೀರಾವರಿ ಪರಿಶೀಲಿಸಿ.',
      'zone_drain': 'ತೇವಾಂಶ ಹೆಚ್ಚಾಗಿದೆ. ಈ ಪ್ರದೇಶಕ್ಕೆ ನೀರು ಕೊಡುವುದನ್ನು ತಪ್ಪಿಸಿ.',
      'zone_spray':
          'ಬೆಚ್ಚಗಿನ/ತೇವ ಪ್ರದೇಶ. ಸಿಂಪಡಿಸುವ ಮೊದಲು ಕೀಟ ಅಥವಾ ರೋಗವನ್ನು ಪರಿಶೀಲಿಸಿ.',
      'zone_spray_fallback':
          'ಈ ಪ್ರದೇಶವನ್ನು ಪರಿಶೀಲಿಸಿ ಮತ್ತು ಸಿಂಪಡಿಸುವ ಮೊದಲು ಆಪರೇಟರ್ ಸಲಹೆ ಪಡೆಯಿರಿ.',
      'zone_water_fallback': 'ಮೊದಲು ಈ ಪ್ರದೇಶಕ್ಕೆ ನೀರು ಕೊಡಿ.',
      'suggestions': 'ಸಲಹೆಗಳು',
      'suggestions_sub':
          'ಈ ಬೆಳೆಗೆ ಸರಳ ಮುಂದಿನ ಕ್ರಮಗಳು. ವಿವರಣೆ ಕೇಳಲು ಸ್ಪೀಕರ್ ಒತ್ತಿರಿ.',
      'no_suggestions':
          'ಸದ್ಯಕ್ಕೆ ಸಲಹೆಗಳಿಲ್ಲ. ಉತ್ತಮ ಸಲಹೆಗಾಗಿ ಬೆಳೆ ಮತ್ತು ಮಣ್ಣಿನ ವರದಿ ಸೇರಿಸಿ.',
      'nearby_stores': 'ಹತ್ತಿರದ ಅಂಗಡಿಗಳು',
      'print_report': 'ವರದಿ ಪ್ರಿಂಟ್ ಮಾಡಿ',
      'suggestions_created': '{count} ಹೊಸ ಸಲಹೆಗಳನ್ನು ರಚಿಸಲಾಗಿದೆ.',
      'suggestions_updated': 'ಸಲಹೆಗಳನ್ನು ನವೀಕರಿಸಲಾಗಿದೆ.',
      'suggestions_error': 'ಸಲಹೆಗಳನ್ನು ರಚಿಸಲಾಗಲಿಲ್ಲ: {error}',
      'priority_high': 'ಹೆಚ್ಚು',
      'priority_medium': 'ಮಧ್ಯಮ',
      'priority_low': 'ಕಡಿಮೆ',
      'sug_water_title': 'ನೀರು ಅಗತ್ಯ: {zones}',
      'sug_water_detail':
          'ಮಣ್ಣಿನ ಸ್ಥಿತಿ {soil}. ಮೊದಲು {zones} ಗೆ ನೀರು ಹಾಯಿಸಿ ತೇವಾಂಶವನ್ನು ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ.',
      'sug_spray_title': 'ಕೀಟ/ಕ್ಷೇತ್ರ ಪರಿಶೀಲನೆ: {zones}',
      'sug_spray_detail':
          '{zones} ನಲ್ಲಿ ಎಲೆಗಳನ್ನು ಪರಿಶೀಲಿಸಿ. ಸಿಂಪಡಿಸುವ ಮೊದಲು ಆಪರೇಟರ್ ಸಲಹೆ ಪಡೆಯಿರಿ.',
      'sug_drain_title': 'ನೀರು ಬಸಿದುಹೋಗುವಿಕೆ ಅಗತ್ಯ: {zones}',
      'sug_drain_detail':
          '{zones} ನಲ್ಲಿ ಹೆಚ್ಚುವರಿ ನೀರು ಬೇರುಗಳಿಗೆ ಹಾನಿ ಮಾಡಬಹುದು. ನೀರಾವರಿ ನಿಲ್ಲಿಸಿ ಮತ್ತು ಬಸಿದುಹೋಗುವಿಕೆಯನ್ನು ಸುಧಾರಿಸಿ.',
      'sug_add_crop_title': 'ಈ ಹೊಲಕ್ಕೆ ಬೆಳೆ ಸೇರಿಸಿ',
      'sug_add_crop_detail':
          'ಧ್ವನಿಯಲ್ಲಿ ಹೇಳಿ: "{field} ನಲ್ಲಿ {crop} ಬೆಳೆ ಸೇರಿಸಿ". ಒಂದು ಸಕ್ರಿಯ ಬೆಳೆ ಸಾಕು.',
      'sug_stage_title': '{crop} ಹಂತ: {stage}',
      'sug_stage_detail_no_date':
          'ಉತ್ತಮ ಸಮಯ ಸಲಹೆಗಳಿಗಾಗಿ ಬಿತ್ತನೆ ದಿನಾಂಕವನ್ನು ನವೀಕರಿಸಿ.',
      'sug_stage_detail_days':
          '{crop} ಬಿತ್ತನೆ ಮಾಡಿ {days} ದಿನಗಳಾಗಿವೆ. ಈ ವಾರ ಬೆಳವಣಿಗೆ ಮತ್ತು ತೇವಾಂಶ ಪರಿಶೀಲಿಸಿ.',
      'sug_soil_title': 'ಮಣ್ಣಿನ ವರದಿ ಪರಿಶೀಲನೆ',
      'sug_soil_detail':
          'NPK/pH ಆಧಾರಿತ ಗೊಬ್ಬರ ಮಾರ್ಗದರ್ಶನಕ್ಕಾಗಿ ಈ ಹೊಲದ ಮಣ್ಣಿನ ಆರೋಗ್ಯ ಕಾರ್ಡ್ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ.',
    },
  };

  String? _selectedFieldId;
  bool _requestedInitialLoad = false;
  String _soilCondition = 'Slight Wet Soil';
  bool _speaking = false;
  String _aiVoiceState = 'idle'; // idle | thinking | speaking | paused | error
  String _explanationText = '';
  String? _aiVoiceError;
  int _speechGeneration = 0;
  final ValueNotifier<int> _aiSheetNotifier = ValueNotifier<int>(0);
  final Map<String, Map<String, String>> _translatedBackendSuggestions = {};
  final Set<String> _translatingSuggestionKeys = {};
  final AudioPlayer _player = AudioPlayer();
  final SarvamService _sarvam = SarvamService();
  static const MethodChannel _screenChannel =
      MethodChannel('com.example.app/screen');

  @override
  void initState() {
    super.initState();
    AppShellController.pendingAutoExplainTab.addListener(_onPendingAutoExplain);
  }

  void _onPendingAutoExplain() {
    if (!mounted) return;
    if (AppShellController.pendingAutoExplainTab.value != 2) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _maybeAutoExplain(AppStateProvider.of(context));
    });
  }

  Future<void> _maybeAutoExplain(AppState appState) async {
    if (!mounted) return;
    if (AppShellController.pendingAutoExplainTab.value != 2) return;
    if (appState.isLoadingFields || appState.isLoadingCrops) {
      debugPrint('[NAV] Waiting for Crop Health data to finish loading...');
      return;
    }
    final consumed = AppShellController.consumePostNavExplain(2);
    if (consumed == null) return;
    debugPrint('[NAV] Destination ready (Crop Health)');
    final fields = appState.fields;
    if (fields.isEmpty) {
      debugPrint('[NAV] Data unavailable (no fields added yet)');
      await _speakPlainText(
        'Crop Health is open. No field is added yet. Use the Add Crop tab to add your first crop.',
        appState.currentLanguage,
      );
      return;
    }
    final selected = fields.firstWhere(
      (f) => f.id == _selectedFieldId,
      orElse: () => fields.first,
    );
    debugPrint('[NAV] Data ready (field=${selected.name}) -> Speech requested');
    await _explainByVoice(selected, appState);
  }

  Future<void> _speakPlainText(String text, String lang) async {
    debugPrint('[TTS] Speech requested (plain, lang=$lang)');
    try {
      final spoken = lang == 'en'
          ? text
          : await _sarvam.translateText(
              text: text,
              sourceLang: 'en',
              targetLang: lang,
            );
      final audio = await _sarvam
          .textToSpeech(text: spoken, languageCode: lang)
          .timeout(const Duration(seconds: 15));
      if (audio != null && audio.isNotEmpty) {
        await _player.setVolume(1.0);
        final tempFile = File(
          '${Directory.systemTemp.path}/agrivyaan_nav_tts.wav',
        );
        await tempFile.writeAsBytes(audio, flush: true);
        await _player.play(DeviceFileSource(tempFile.path));
        debugPrint('[TTS] Speech started');
        return;
      }
    } catch (e) {
      debugPrint('[TTS] Sarvam plain TTS failed ($e), trying native');
    }
    try {
      await _screenChannel.invokeMethod<bool>('speakText', {
        'text': text,
        'language': lang,
      });
    } catch (_) {}
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final appState = AppStateProvider.of(context);
    if (!_requestedInitialLoad) {
      _requestedInitialLoad = true;
      WidgetsBinding.instance.addPostFrameCallback((_) async {
        if (!mounted || !appState.isLoggedIn) {
          if (mounted) await _maybeAutoExplain(appState);
          return;
        }
        if (appState.fields.isEmpty && !appState.isLoadingFields) {
          await appState.refreshFields();
        }
        if (appState.crops.isEmpty && !appState.isLoadingCrops) {
          await appState.refreshCrops();
        }
        if (appState.suggestions.isEmpty && !appState.isLoadingSuggestions) {
          await appState.refreshSuggestions();
        }
        if (mounted) await _maybeAutoExplain(appState);
      });
    } else {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _maybeAutoExplain(appState);
      });
    }
  }

  @override
  void dispose() {
    _speechGeneration++;
    AppShellController.pendingAutoExplainTab
        .removeListener(_onPendingAutoExplain);
    _aiSheetNotifier.dispose();
    _player.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final appState = AppStateProvider.of(context);
    final fields = appState.fields;
    CropField? selected;
    if (fields.isNotEmpty) {
      selected = fields.firstWhere(
        (f) => f.id == _selectedFieldId,
        orElse: () => fields.first,
      );
      _selectedFieldId = selected.id;
    }

    final lang = appState.currentLanguage;
    if (selected != null) {
      _ensureBackendSuggestionsTranslated(appState, selected);
    }

    return Scaffold(
      backgroundColor: const Color(0xFFF5F8FF),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF0B1F3A),
        elevation: 0,
        title: Text(
          _uiText('crop_health', lang),
          style: const TextStyle(fontWeight: FontWeight.w800),
        ),
        actions: [
          PopupMenuButton<String>(
            tooltip: _uiText('change_language', lang),
            initialValue: _languageKey(lang),
            onSelected: (code) async {
              if (_speaking) await _stopAllSpeech();
              appState.setLanguage(code);
              if (mounted) setState(() {});
            },
            itemBuilder: (_) => _supportedLanguages
                .map(
                  (item) => PopupMenuItem<String>(
                    value: item['code']!,
                    child: Row(
                      children: [
                        if (_languageKey(lang) == item['code'])
                          const Icon(Icons.check, size: 16, color: Color(0xFF0A66FF))
                        else
                          const SizedBox(width: 16),
                        const SizedBox(width: 8),
                        Text(item['label']!),
                      ],
                    ),
                  ),
                )
                .toList(),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: const Color(0xFFEAF2FF),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.translate_rounded, size: 16, color: Color(0xFF0A66FF)),
                    const SizedBox(width: 4),
                    Text(
                      _languageKey(lang).toUpperCase(),
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        color: Color(0xFF0A66FF),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          IconButton(
            tooltip: _uiText('explain_voice', lang),
            onPressed: selected == null
                ? null
                : () => _explainByVoice(selected!, appState),
            icon: Icon(
              _speaking ? Icons.stop_circle_outlined : Icons.volume_up_outlined,
            ),
          ),
          IconButton(
            tooltip: _uiText('refresh', lang),
            onPressed: () async => appState.refreshAll(),
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      body: SafeArea(
        bottom: false,
        child: RefreshIndicator(
          onRefresh: () async => appState.refreshAll(),
          child: ListView(
            padding: EdgeInsets.fromLTRB(
              16,
              12,
              16,
              120 + MediaQuery.paddingOf(context).bottom,
            ),
            children: [
              if (appState.isLoadingData && fields.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 40),
                  child: Center(child: CircularProgressIndicator()),
                )
              else if (selected == null)
                _buildNoFieldCard(context, lang)
              else ...[
                _buildRemainingInquiriesTopBar(context, selected),
                const SizedBox(height: 10),
                _buildFieldSelector(fields, selected),
                const SizedBox(height: 12),
                AiHighlightAnchor(
                  targetKey: 'crop_health_summary',
                  child: _buildCropSummaryCard(selected, appState),
                ),
                const SizedBox(height: 12),
                _buildSoilConditionCard(selected, lang),
                const SizedBox(height: 12),
                AiHighlightAnchor(
                  targetKey: 'crop_health_map',
                  child: _buildMapCard(selected, lang),
                ),
                const SizedBox(height: 12),
                _buildFieldInquiriesCard(context, selected),
                const SizedBox(height: 12),
                _buildOfflineMapSpotsCard(context, selected),
                const SizedBox(height: 12),
                _buildSuggestionsCard(context, selected, appState),
                const SizedBox(height: 12),
                _buildDroneBookingHistoryCard(context, selected, appState),
              ],
            ],
          ),
        ),
      ),
      floatingActionButton: selected == null
          ? null
          : Padding(
              padding: EdgeInsets.only(
                bottom: 74 + MediaQuery.paddingOf(context).bottom,
              ),
              child: _buildFloatingAiVoiceButton(selected, appState),
            ),
    );
  }

  Widget _buildRemainingInquiriesTopBar(BuildContext context, CropField field) {
    return FutureBuilder<Map<String, dynamic>>(
      future: ApiService.getFieldInquiriesWithFallback(
        fieldId: int.tryParse(field.id),
        fieldName: field.name,
      ),
      builder: (context, snapshot) {
        final summary = Map<String, dynamic>.from(
          (snapshot.data?['summary'] as Map?) ?? const {},
        );
        final total = (summary['total'] is num) ? (summary['total'] as num).toInt() : 0;
        final resolved = (summary['resolved'] is num) ? (summary['resolved'] as num).toInt() : 0;
        final remaining = (total - resolved).clamp(0, 999);
        if (remaining == 0 && snapshot.connectionState == ConnectionState.done) {
          return const SizedBox.shrink();
        }
        return InkWell(
          borderRadius: BorderRadius.circular(14),
          onTap: () async {
            await Navigator.of(context).push(
              MaterialPageRoute(
                builder: (_) => FieldInquiriesScreen(
                  fieldId: int.tryParse(field.id),
                  fieldName: field.name,
                ),
              ),
            );
            if (mounted) setState(() {});
          },
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            decoration: BoxDecoration(
              color: const Color(0xFFFFF7ED),
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: Colors.orange.shade200),
            ),
            child: Row(
              children: [
                Icon(Icons.pending_actions, color: Colors.orange.shade800, size: 20),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    remaining > 0
                        ? '$remaining Remaining Inquiries'
                        : 'Field Inquiries',
                    style: TextStyle(
                      fontWeight: FontWeight.w700,
                      fontSize: 13.5,
                      color: Colors.orange.shade900,
                    ),
                  ),
                ),
                Text(
                  'Open',
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 12.5,
                    color: Colors.orange.shade800,
                  ),
                ),
                const SizedBox(width: 2),
                Icon(Icons.chevron_right, size: 18, color: Colors.orange.shade800),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildOfflineMapSpotsCard(BuildContext context, CropField field) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: Colors.blue.shade100),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: const Color(0xFFEFF6FF),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: const Icon(Icons.map_outlined, color: Color(0xFF1D4ED8), size: 22),
              ),
              const SizedBox(width: 12),
              const Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Offline Map & Spots',
                      style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w800),
                    ),
                    Text(
                      'View highlighted spots and walk to them.',
                      style: TextStyle(fontSize: 12, color: Colors.black54),
                    ),
                  ],
                ),
              ),
              FilledButton.tonal(
                onPressed: () {
                  Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => const FieldExplorerScreen()),
                  );
                },
                child: const Text('Open Map'),
              ),
            ],
          ),
          const SizedBox(height: 10),
          FutureBuilder<Map<String, dynamic>>(
            future: ApiService.getFieldInquiriesWithFallback(
              fieldId: int.tryParse(field.id),
              fieldName: field.name,
            ),
            builder: (context, snapshot) {
              final items = (snapshot.data?['items'] as List? ?? const [])
                  .whereType<Map>()
                  .where((e) => e['latitude'] != null && e['longitude'] != null)
                  .toList();
              if (items.isEmpty) return const SizedBox.shrink();
              return Wrap(
                spacing: 8,
                runSpacing: 8,
                children: items.take(4).map((item) {
                  final zone = item['zone_id']?.toString() ?? 'Spot';
                  final lat = (item['latitude'] as num).toDouble();
                  final lon = (item['longitude'] as num).toDouble();
                  final type = item['inquiry_type']?.toString() ?? '';
                  final isWater = type.contains('growth');
                  return ActionChip(
                    avatar: Icon(
                      isWater ? Icons.water_drop_outlined : Icons.bug_report_outlined,
                      size: 16,
                      color: const Color(0xFF1D4ED8),
                    ),
                    label: Text('Navigate Zone $zone'),
                    onPressed: () {
                      Navigator.of(context).push(
                        MaterialPageRoute(
                          builder: (_) => FieldNavigationScreen(
                            targetName: 'Zone $zone',
                            target: ExplorerLatLng(lat, lon),
                            isArea: true,
                            actionCategory: isWater ? 'water' : 'pest',
                            arrivalAction: isWater
                                ? 'Check water & soil moisture here.'
                                : 'Check for pests or leaf spots here.',
                          ),
                        ),
                      );
                    },
                  );
                }).toList(),
              );
            },
          ),
        ],
      ),
    );
  }

  Widget _buildFieldInquiriesCard(BuildContext context, CropField field) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: Colors.green.shade100),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.04),
            blurRadius: 10,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: () {
          Navigator.of(context).push(
            MaterialPageRoute(
              builder: (_) => FieldInquiriesScreen(
                fieldId: int.tryParse(field.id),
                fieldName: field.name,
              ),
            ),
          );
        },
        child: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: const Color(0xFFECFDF5),
                borderRadius: BorderRadius.circular(12),
              ),
              child: const Icon(
                Icons.fact_check_outlined,
                color: Color(0xFF1B5E20),
                size: 26,
              ),
            ),
            const SizedBox(width: 14),
            const Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Field Inquiries',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w800,
                      color: Color(0xFF1B5E20),
                    ),
                  ),
                  SizedBox(height: 3),
                  Text(
                    'Verify unusual crop zones.',
                    style: TextStyle(fontSize: 12.5, color: Colors.black54),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 8),
            const Icon(Icons.chevron_right, color: Color(0xFF1B5E20)),
          ],
        ),
      ),
    );
  }

  Widget _buildNoFieldCard(BuildContext context, String lang) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFDBE7F8)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            _uiText('no_crop_added_yet', lang),
            style: const TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w800,
              color: Color(0xFF0B1F3A),
            ),
          ),
          const SizedBox(height: 8),
          Text(
            _uiText('add_crop_hint', lang),
            style: const TextStyle(color: Color(0xFF5B6B82), height: 1.4),
          ),
          const SizedBox(height: 14),
          ElevatedButton.icon(
            onPressed: () => AppShellController.tabIndex.value = 1,
            icon: const Icon(Icons.add_location_alt_outlined),
            label: Text(_uiText('go_to_add_crop', lang)),
            style: ElevatedButton.styleFrom(
              backgroundColor: const Color(0xFF0A66FF),
              foregroundColor: Colors.white,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildFieldSelector(List<CropField> fields, CropField selected) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: const Color(0xFFDBE7F8)),
      ),
      child: DropdownButtonHideUnderline(
        child: DropdownButton<String>(
          value: selected.id,
          isExpanded: true,
          icon: const Icon(Icons.keyboard_arrow_down_rounded),
          items: fields
              .map(
                (f) => DropdownMenuItem(
                  value: f.id,
                  child: Text(f.name, overflow: TextOverflow.ellipsis),
                ),
              )
              .toList(),
          onChanged: (v) => setState(() => _selectedFieldId = v),
        ),
      ),
    );
  }

  Widget _buildCropSummaryCard(CropField field, AppState appState) {
    final lang = appState.currentLanguage;
    final crop = _cropForField(appState, field);
    final cropName = (crop?.cropName.isNotEmpty == true
        ? crop!.cropName
        : (field.crop.isNotEmpty
            ? field.crop
            : _uiText('no_crop_added', lang)));
    final variety = crop?.variety;
    final stage = crop?.growthStage ?? field.cropStage;
    final sowing = crop?.sowingDate ?? field.sowingDate;
    final days = _daysSince(sowing);
    final health = field.healthScore;
    final healthLabel = health >= 75
        ? _uiText('status_good', lang)
        : health >= 50
        ? _uiText('status_watch', lang)
        : _uiText('status_action', lang);
    final healthColor = health >= 75
        ? const Color(0xFF0A66FF)
        : health >= 50
        ? const Color(0xFFF9A825)
        : const Color(0xFFD84315);
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      _uiText('current_crop', lang),
                      style: const TextStyle(
                        color: Color(0xFF5B6B82),
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      variety != null && variety.isNotEmpty
                          ? '$cropName ($variety)'
                          : cropName,
                      style: const TextStyle(
                        fontSize: 22,
                        fontWeight: FontWeight.w800,
                        color: Color(0xFF0B1F3A),
                      ),
                    ),
                  ],
                ),
              ),
              _statusChip(
                healthLabel,
                healthColor,
                health >= 75
                    ? Icons.check_circle
                    : health >= 50
                    ? Icons.visibility
                    : Icons.warning_amber_rounded,
              ),
            ],
          ),
          const SizedBox(height: 14),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              _metricChip(
                Icons.square_foot,
                _uiText('area', lang),
                '${field.area.toStringAsFixed(field.area % 1 == 0 ? 0 : 1)} ${field.areaUnit}',
              ),
              _metricChip(
                Icons.grass,
                _uiText('stage', lang),
                stage.isEmpty ? _uiText('not_set', lang) : stage,
              ),
              _metricChip(
                Icons.calendar_today,
                _uiText('sowing', lang),
                sowing.isEmpty ? _uiText('not_set', lang) : sowing,
              ),
              _metricChip(
                Icons.timelapse,
                _uiText('days', lang),
                days == null
                    ? _uiText('unknown', lang)
                    : _uiText('days_value', lang, {'days': '$days'}),
              ),
              _metricChip(Icons.favorite, _uiText('health', lang), '$health / 100'),
              _metricChip(
                Icons.water_drop,
                _uiText('moisture', lang),
                field.moistureStatus,
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildSoilConditionCard(CropField field, String lang) {
    const options = ['Dry Soil', 'Slight Wet Soil', 'Wet Soil', 'Too Wet'];
    IconData iconFor(String v) {
      switch (v) {
        case 'Dry Soil':
          return Icons.wb_sunny_outlined;
        case 'Too Wet':
          return Icons.water;
        case 'Wet Soil':
          return Icons.water_drop;
        default:
          return Icons.water_drop_outlined;
      }
    }

    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.touch_app_outlined, color: Color(0xFF0A66FF)),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  _uiText('soil_condition_title', lang),
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            _uiText('soil_condition_sub', lang),
            style: const TextStyle(color: Color(0xFF5B6B82)),
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final option in options)
                ChoiceChip(
                  avatar: Icon(
                    iconFor(option),
                    size: 18,
                    color: _soilCondition == option
                        ? Colors.white
                        : const Color(0xFF0A66FF),
                  ),
                  label: Text(_soilLabel(option, lang)),
                  selected: _soilCondition == option,
                  selectedColor: const Color(0xFF0A66FF),
                  labelStyle: TextStyle(
                    color: _soilCondition == option
                        ? Colors.white
                        : const Color(0xFF0B1F3A),
                    fontWeight: FontWeight.w600,
                  ),
                  onSelected: (_) => setState(() => _soilCondition = option),
                ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildMapCard(CropField field, String lang) {
    final zones = _zonesForDisplay(field, lang);
    final waterZones = zones
        .where((z) => z.action == ZoneAction.water)
        .toList();
    final pestZones = zones.where((z) => z.action == ZoneAction.spray).toList();
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.satellite_alt_rounded, color: Color(0xFF0A66FF)),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  _uiText('selected_crop_map', lang),
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                decoration: BoxDecoration(
                  color: const Color(0xFFEAF2FF),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Text(
                  _uiText('live_map', lang),
                  style: const TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF0A66FF),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            waterZones.isEmpty && pestZones.isEmpty
                ? _uiText('map_stable', lang, {'field': field.name})
                : _uiText('map_attention', lang, {
                    'field': field.name,
                    'water': '${waterZones.length}',
                    'spray': '${pestZones.length}',
                  }),
            style: const TextStyle(color: Color(0xFF5B6B82), height: 1.35),
          ),
          const SizedBox(height: 12),
          CropFieldMap(fieldName: field.name, healthScore: field.healthScore),
          const SizedBox(height: 10),
          Wrap(
            spacing: 10,
            runSpacing: 8,
            children: [
              _LegendDot(
                color: const Color(0xFFD84315),
                label: _uiText('water_now', lang),
              ),
              _LegendDot(
                color: const Color(0xFFF9A825),
                label: _uiText('pest_check', lang),
              ),
              _LegendDot(
                color: const Color(0xFF43A047),
                label: _uiText('healthy', lang),
              ),
              _LegendDot(
                color: const Color(0xFF1E88E5),
                label: _uiText('too_wet_drain', lang),
              ),
            ],
          ),
          const SizedBox(height: 12),
          ...zones.map(_zoneTile),
        ],
      ),
    );
  }

  Widget _zoneTile(_ZoneView z) {
    final color = z.color;
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.06),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withValues(alpha: 0.25)),
      ),
      child: Row(
        children: [
          Icon(
            z.action == ZoneAction.water
                ? Icons.water_drop
                : z.action == ZoneAction.spray
                ? Icons.bug_report
                : z.action == ZoneAction.drain
                ? Icons.waves
                : Icons.eco,
            color: color,
            size: 20,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  z.name,
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
                Text(
                  z.message,
                  style: const TextStyle(
                    fontSize: 12,
                    color: Color(0xFF5B6B82),
                  ),
                ),
              ],
            ),
          ),
          Text(
            '${z.moisture.round()}%',
            style: TextStyle(fontWeight: FontWeight.w800, color: color),
          ),
        ],
      ),
    );
  }

  Widget _buildSuggestionsCard(
    BuildContext context,
    CropField field,
    AppState appState,
  ) {
    final lang = appState.currentLanguage;
    final items = _allSuggestionsForField(field, appState);
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.lightbulb_outline, color: Color(0xFFF9A825)),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  _uiText('suggestions', lang),
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
              ),
              TextButton(
                onPressed: () async {
                  try {
                    final count = await appState.generateSuggestions();
                    if (!context.mounted) return;
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(
                        content: Text(
                          count > 0
                              ? _uiText(
                                  'suggestions_created',
                                  lang,
                                  {'count': '$count'},
                                )
                              : _uiText('suggestions_updated', lang),
                        ),
                      ),
                    );
                  } catch (e) {
                    if (!context.mounted) return;
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(
                        content: Text(
                          _uiText('suggestions_error', lang, {'error': '$e'}),
                        ),
                      ),
                    );
                  }
                },
                child: Text(_uiText('refresh', lang)),
              ),
            ],
          ),
          const SizedBox(height: 4),
          Text(
            _uiText('suggestions_sub', lang),
            style: const TextStyle(color: Color(0xFF5B6B82)),
          ),
          const SizedBox(height: 12),
          if (items.isEmpty)
            Text(
              _uiText('no_suggestions', lang),
              style: const TextStyle(color: Color(0xFF5B6B82)),
            )
          else
            ...items.take(6).map((s) => _suggestionTile(s, lang)),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () {
                    Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) => const StoresScreen(),
                      ),
                    );
                  },
                  icon: const Icon(Icons.storefront_outlined, size: 18),
                  label: Text(_uiText('nearby_stores', lang)),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: const Color(0xFF0A66FF),
                    side: const BorderSide(color: Color(0xFFBFDBFE)),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                    padding: const EdgeInsets.symmetric(vertical: 11),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: ElevatedButton.icon(
                  onPressed: () =>
                      _showPrintableReport(context, field, items),
                  icon: const Icon(Icons.print_rounded, size: 18),
                  label: Text(_uiText('print_report', lang)),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFF0A66FF),
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                    padding: const EdgeInsets.symmetric(vertical: 11),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _suggestionTile(_DerivedSuggestion s, String lang) {
    final color = s.priority == 'high'
        ? const Color(0xFFD84315)
        : s.priority == 'medium'
        ? const Color(0xFFF9A825)
        : const Color(0xFF0A66FF);
    final priorityLabel = s.priority == 'high'
        ? _uiText('priority_high', lang)
        : s.priority == 'medium'
        ? _uiText('priority_medium', lang)
        : _uiText('priority_low', lang);
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.05),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: color.withValues(alpha: 0.18)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(s.icon, color: color, size: 20),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  s.title,
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF0B1F3A),
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  s.detail,
                  style: const TextStyle(
                    fontSize: 12,
                    color: Color(0xFF5B6B82),
                    height: 1.35,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Text(
            priorityLabel,
            style: TextStyle(
              fontSize: 10,
              fontWeight: FontWeight.w800,
              color: color,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildDroneBookingHistoryCard(
    BuildContext context,
    CropField field,
    AppState appState,
  ) {
    final bookings = appState.scans
        .where((scan) => scan.fieldId == field.id)
        .toList();

    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.flight_takeoff_rounded, color: Color(0xFF0A66FF)),
              SizedBox(width: 8),
              Text(
                'Drone Booking History',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                  color: Color(0xFF0B1F3A),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (bookings.isEmpty)
            Text(
              'No drone bookings for ${field.name} yet.',
              style: const TextStyle(color: Color(0xFF5B6B82)),
            )
          else
            ...bookings.map((scan) {
              final canCancelStatus =
                  scan.status == DroneScanStatus.requested ||
                  scan.status == DroneScanStatus.scheduled ||
                  scan.status == DroneScanStatus.droneAssigned;
              final canCancel = scan.canCancelAt(DateTime.now());
              return Container(
                margin: const EdgeInsets.only(bottom: 10),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFF7FAFF),
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: const Color(0xFFDBE7F8)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            scan.scanType,
                            style: const TextStyle(
                              fontWeight: FontWeight.w700,
                              color: Color(0xFF0B1F3A),
                            ),
                          ),
                        ),
                        Text(
                          scan.status.displayName,
                          style: const TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w800,
                            color: Color(0xFF0A66FF),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Scheduled: ${scan.date} @ ${scan.time}',
                      style: const TextStyle(
                        fontSize: 12,
                        color: Color(0xFF5B6B82),
                      ),
                    ),
                    if (scan.status != DroneScanStatus.cancelled)
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton.icon(
                          onPressed: canCancel
                              ? () => _confirmDroneBookingCancellation(
                                  context,
                                  appState,
                                  scan,
                                )
                              : null,
                          icon: const Icon(Icons.cancel_outlined, size: 18),
                          label: Text(
                            canCancel
                                ? 'Cancel booking'
                                : canCancelStatus && scan.createdAt != null
                                ? 'Cancellation window closed (8 hours)'
                                : 'Cancellation unavailable',
                          ),
                          style: TextButton.styleFrom(
                            foregroundColor: const Color(0xFFD84315),
                            disabledForegroundColor: const Color(0xFF8290A3),
                          ),
                        ),
                      ),
                  ],
                ),
              );
            }),
        ],
      ),
    );
  }

  Future<void> _confirmDroneBookingCancellation(
    BuildContext context,
    AppState appState,
    DroneScan scan,
  ) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Cancel drone booking?'),
        content: const Text(
          'You can cancel a drone booking only within 8 hours of placing it.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Keep booking'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Cancel booking'),
          ),
        ],
      ),
    );
    if (confirmed != true || !context.mounted) return;

    try {
      final cancelled = await appState.cancelDroneScan(scan.id);
      if (!context.mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            cancelled
                ? 'Drone booking cancelled.'
                : 'Unable to cancel. The 8-hour window may have expired.',
          ),
        ),
      );
    } on ApiException catch (e) {
      if (!context.mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Widget _card({required Widget child}) => Container(
    padding: const EdgeInsets.all(16),
    decoration: BoxDecoration(
      color: Colors.white,
      borderRadius: BorderRadius.circular(18),
      border: Border.all(color: const Color(0xFFDBE7F8)),
    ),
    child: child,
  );

  Widget _statusChip(String label, Color color, IconData icon) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
    decoration: BoxDecoration(
      color: color.withValues(alpha: 0.12),
      borderRadius: BorderRadius.circular(20),
    ),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 16, color: color),
        const SizedBox(width: 4),
        Text(
          label,
          style: TextStyle(
            color: color,
            fontWeight: FontWeight.w700,
            fontSize: 12,
          ),
        ),
      ],
    ),
  );

  Widget _metricChip(IconData icon, String label, String value) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
    decoration: BoxDecoration(
      color: const Color(0xFFF5F8FF),
      borderRadius: BorderRadius.circular(12),
      border: Border.all(color: const Color(0xFFDBE7F8)),
    ),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 15, color: const Color(0xFF0A66FF)),
        const SizedBox(width: 6),
        Text(
          '$label: ',
          style: const TextStyle(fontSize: 12, color: Color(0xFF5B6B82)),
        ),
        Text(
          value,
          style: const TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w700,
            color: Color(0xFF0B1F3A),
          ),
        ),
      ],
    ),
  );

  CropModel? _cropForField(AppState appState, CropField field) {
    final fieldId = int.tryParse(field.id);
    for (final crop in appState.crops) {
      if (crop.status == 'active' && fieldId != null && crop.fieldId == fieldId)
        return crop;
    }
    for (final crop in appState.crops) {
      if (fieldId != null && crop.fieldId == fieldId) return crop;
    }
    return null;
  }

  int? _daysSince(String? raw) {
    if (raw == null || raw.trim().isEmpty) return null;
    final d = DateTime.tryParse(raw.trim());
    if (d == null) return null;
    return DateTime.now().difference(DateTime(d.year, d.month, d.day)).inDays;
  }

  List<_ZoneView> _zonesForDisplay(CropField field, String lang) {
    final base = field.moistureStatus.toUpperCase() == 'LOW'
        ? 28.0
        : field.moistureStatus.toUpperCase() == 'HIGH'
        ? 68.0
        : 46.0;
    final langCode = _languageKey(lang);
    final phrases =
        _explanationTranslations[langCode] ?? _explanationTranslations['en']!;
    final names = [
      phrases['north_zone'] ?? 'North zone',
      phrases['east_zone'] ?? 'East zone',
      phrases['south_zone'] ?? 'South zone',
      phrases['west_zone'] ?? 'West zone',
    ];
    final moistures = [base - 10, base + 8, base - 2, base + 14];
    return List.generate(4, (i) {
      final m = moistures[i].clamp(10.0, 95.0);
      var action = ZoneAction.ok;
      var msg = _uiText('zone_ok', lang);
      if (_soilCondition == 'Dry Soil' || _soilCondition == 'Slight Wet Soil') {
        if (m < 35) {
          action = ZoneAction.water;
          msg = _uiText('zone_water_low', lang);
        } else if (m < 45) {
          action = ZoneAction.watch;
          msg = _uiText('zone_watch', lang);
        }
      } else {
        // Wet Soil
        if (m > 75) {
          action = ZoneAction.drain;
          msg = _uiText('zone_drain', lang);
        } else if (i == 1) {
          action = ZoneAction.spray;
          msg = _uiText('zone_spray', lang);
        }
      }
      // Use existing field zone signals when available.
      if (field.zones.isNotEmpty && i < field.zones.length) {
        final z = field.zones[i];
        final status = z.status.toLowerCase();
        if (status.contains('pest') ||
            status.contains('disease') ||
            status.contains('blight')) {
          action = ZoneAction.spray;
          msg = z.recommendation.isNotEmpty
              ? z.recommendation
              : _uiText('zone_spray_fallback', lang);
        } else if (status.contains('water') ||
            status.contains('moisture') ||
            z.moisture < 35) {
          action = ZoneAction.water;
          msg = z.recommendation.isNotEmpty
              ? z.recommendation
              : _uiText('zone_water_fallback', lang);
        }
      }
      final color = action == ZoneAction.water
          ? const Color(0xFFD84315)
          : action == ZoneAction.spray
          ? const Color(0xFFF9A825)
          : action == ZoneAction.drain
          ? const Color(0xFF1E88E5)
          : action == ZoneAction.watch
          ? const Color(0xFFFB8C00)
          : const Color(0xFF43A047);
      return _ZoneView(
        name: names[i],
        moisture: m,
        action: action,
        color: color,
        message: msg,
      );
    });
  }

  List<_DerivedSuggestion> _derivedSuggestions(
    CropField field,
    AppState appState,
  ) {
    final lang = appState.currentLanguage;
    final out = <_DerivedSuggestion>[];
    final zones = _zonesForDisplay(field, lang);
    final water = zones
        .where((z) => z.action == ZoneAction.water)
        .map((z) => z.name)
        .join(', ');
    final spray = zones
        .where((z) => z.action == ZoneAction.spray)
        .map((z) => z.name)
        .join(', ');
    final drain = zones
        .where((z) => z.action == ZoneAction.drain)
        .map((z) => z.name)
        .join(', ');
    final soilLabel = _soilLabel(_soilCondition, lang);
    if (water.isNotEmpty) {
      out.add(
        _DerivedSuggestion(
          title: _uiText('sug_water_title', lang, {'zones': water}),
          detail: _uiText('sug_water_detail', lang, {
            'soil': soilLabel,
            'zones': water,
          }),
          priority: 'high',
          icon: Icons.water_drop,
        ),
      );
    }
    if (spray.isNotEmpty) {
      out.add(
        _DerivedSuggestion(
          title: _uiText('sug_spray_title', lang, {'zones': spray}),
          detail: _uiText('sug_spray_detail', lang, {'zones': spray}),
          priority: 'medium',
          icon: Icons.bug_report,
        ),
      );
    }
    if (drain.isNotEmpty) {
      out.add(
        _DerivedSuggestion(
          title: _uiText('sug_drain_title', lang, {'zones': drain}),
          detail: _uiText('sug_drain_detail', lang, {'zones': drain}),
          priority: 'high',
          icon: Icons.waves,
        ),
      );
    }
    final crop = _cropForField(appState, field);
    if (crop == null) {
      out.add(
        _DerivedSuggestion(
          title: _uiText('sug_add_crop_title', lang),
          detail: _uiText('sug_add_crop_detail', lang, {
            'crop': field.crop.isNotEmpty ? field.crop : 'wheat',
            'field': field.name,
          }),
          priority: 'medium',
          icon: Icons.add_circle_outline,
        ),
      );
    } else {
      final days = _daysSince(crop.sowingDate);
      out.add(
        _DerivedSuggestion(
          title: _uiText('sug_stage_title', lang, {
            'crop': crop.cropName,
            'stage': crop.growthStage,
          }),
          detail: days == null
              ? _uiText('sug_stage_detail_no_date', lang)
              : _uiText('sug_stage_detail_days', lang, {
                  'crop': crop.cropName,
                  'days': '$days',
                }),
          priority: 'low',
          icon: Icons.timeline,
        ),
      );
    }
    out.add(
      _DerivedSuggestion(
        title: _uiText('sug_soil_title', lang),
        detail: _uiText('sug_soil_detail', lang),
        priority: 'low',
        icon: Icons.description_outlined,
      ),
    );
    return out;
  }

  List<_DerivedSuggestion> _allSuggestionsForField(
    CropField field,
    AppState appState,
  ) {
    final lang = _languageKey(appState.currentLanguage);
    final suggestions = appState.suggestions
        .where(
          (s) =>
              s.status == 'open' &&
              (s.fieldId == null || s.fieldId.toString() == field.id),
        )
        .toList();
    final derived = _derivedSuggestions(field, appState);
    return [
      ...derived,
      ...suggestions.map((s) {
        final cacheKey = '${lang}_${s.id}';
        final cached = _translatedBackendSuggestions[cacheKey];
        return _DerivedSuggestion(
          title: cached?['title'] ?? s.title,
          detail: cached?['detail'] ?? s.description,
          priority: s.priority,
          icon: Icons.tips_and_updates_outlined,
        );
      }),
    ];
  }

  void _ensureBackendSuggestionsTranslated(AppState appState, CropField field) {
    final lang = _languageKey(appState.currentLanguage);
    if (lang == 'en') return;
    final openSuggestions = appState.suggestions
        .where(
          (s) =>
              s.status == 'open' &&
              (s.fieldId == null || s.fieldId.toString() == field.id),
        )
        .toList();
    for (final s in openSuggestions) {
      final cacheKey = '${lang}_${s.id}';
      if (_translatedBackendSuggestions.containsKey(cacheKey) ||
          _translatingSuggestionKeys.contains(cacheKey)) {
        continue;
      }
      _translatingSuggestionKeys.add(cacheKey);
      unawaited(() async {
        try {
          final title = await _sarvam.translateText(
            text: s.title,
            sourceLang: 'en',
            targetLang: lang,
          );
          final detail = s.description.trim().isEmpty
              ? ''
              : await _sarvam.translateText(
                  text: s.description,
                  sourceLang: 'en',
                  targetLang: lang,
                );
          _translatedBackendSuggestions[cacheKey] = {
            'title': title,
            'detail': detail,
          };
          if (mounted) setState(() {});
        } catch (e) {
          debugPrint('[AI] Suggestion translation skipped ($cacheKey): $e');
        } finally {
          _translatingSuggestionKeys.remove(cacheKey);
        }
      }());
    }
  }

  Widget _buildFloatingAiVoiceButton(CropField field, AppState appState) {
    final isThinking = _aiVoiceState == 'thinking';
    final isSpeaking = _aiVoiceState == 'speaking';
    final isError = _aiVoiceState == 'error';

    return Tooltip(
      message: _assistantUiText('ask', appState.currentLanguage),
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: () => _openAiAssistantSheet(field, appState),
          customBorder: const CircleBorder(),
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 260),
            width: 60,
            height: 60,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: LinearGradient(
                colors: isError
                    ? const [Color(0xFFDC2626), Color(0xFFEF4444)]
                    : const [Color(0xFF0A66FF), Color(0xFF3B82F6)],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              boxShadow: [
                BoxShadow(
                  color: (isError
                          ? const Color(0xFFEF4444)
                          : const Color(0xFF0A66FF))
                      .withValues(alpha: isSpeaking ? 0.55 : 0.35),
                  blurRadius: isSpeaking ? 20 : 12,
                  spreadRadius: isSpeaking ? 3 : 1,
                  offset: const Offset(0, 4),
                ),
              ],
              border: Border.all(
                color: Colors.white.withValues(alpha: 0.8),
                width: 2,
              ),
            ),
            child: Center(
              child: isThinking
                  ? const SizedBox(
                      width: 24,
                      height: 24,
                      child: CircularProgressIndicator(
                        strokeWidth: 2.5,
                        valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                      ),
                    )
                  : Icon(
                      isSpeaking
                          ? Icons.graphic_eq_rounded
                          : isError
                              ? Icons.error_outline_rounded
                              : Icons.graphic_eq_rounded,
                      color: Colors.white,
                      size: 28,
                    ),
            ),
          ),
        ),
      ),
    );
  }

  String _buildSectionBySectionExplanation(CropField field, AppState appState) {
    final language = _languageKey(appState.currentLanguage);
    final zones = _zonesForDisplay(field, appState.currentLanguage);
    final crop = _cropForField(appState, field);
    final cropName = crop?.cropName ??
        (field.crop.isEmpty
            ? _uiText('no_crop_added', appState.currentLanguage)
            : field.crop);
    final stage = crop?.growthStage ?? field.cropStage;
    final sowing = crop?.sowingDate ?? field.sowingDate;
    final days = _daysSince(sowing);
    final waterCount = zones.where((z) => z.action == ZoneAction.water).length;
    final sprayCount = zones.where((z) => z.action == ZoneAction.spray).length;
    final areaText = field.area > 0
        ? '${field.area.toStringAsFixed(field.area % 1 == 0 ? 0 : 1)} ${field.areaUnit}'
        : _uiText('unknown', appState.currentLanguage);
    final phrases =
        _explanationTranslations[language] ?? _explanationTranslations['en']!;

    String render(String key, Map<String, String> values) {
      var text = phrases[key] ?? _explanationTranslations['en']![key] ?? '';
      for (final entry in values.entries) {
        text = text.replaceAll('{${entry.key}}', entry.value);
      }
      return text;
    }

    final soilKey = switch (_soilCondition) {
      'Dry Soil' => 'soil_dry',
      'Slight Wet Soil' => 'soil_slight',
      'Wet Soil' => 'soil_wet',
      'Too Wet' => 'soil_too_wet',
      _ => 'soil_slight',
    };

    final buffer = StringBuffer()
      ..writeln(render('intro', {
        'field': field.name,
        'crop': cropName,
        'area': areaText,
      }))
      ..writeln(render('health', {'score': '${field.healthScore}'}));

    if (stage.trim().isNotEmpty || field.moistureStatus.trim().isNotEmpty) {
      final stageValue = stage.trim().isEmpty
          ? _uiText('not_set', appState.currentLanguage)
          : stage;
      final moistureValue = field.moistureStatus.trim().isEmpty
          ? _uiText('unknown', appState.currentLanguage)
          : field.moistureStatus;
      buffer.writeln(
        days == null
            ? render('crop_stage_no_days', {
                'stage': stageValue,
                'moisture': moistureValue,
              })
            : render('crop_stage', {
                'stage': stageValue,
                'days': '$days',
                'moisture': moistureValue,
              }),
      );
    }

    buffer.writeln(render('counts', {
      'water': '$waterCount',
      'spray': '$sprayCount',
    }));

    for (final z in zones) {
      final moisturePct = z.moisture.round();
      buffer.writeln(render('zone', {
        'name': z.name,
        'moisture': '$moisturePct',
        'status': phrases[z.action.name] ?? phrases['ok']!,
      }));
    }

    buffer.writeln(render('overall', {'soil': phrases[soilKey]!}));

    final suggestions = _allSuggestionsForField(field, appState).take(3).toList();
    if (suggestions.isNotEmpty) {
      buffer.writeln(render('suggestions_intro', const {}));
      for (final s in suggestions) {
        buffer.writeln(render('suggestion_item', {
          'title': s.title,
          'detail': s.detail,
        }));
      }
    }

    return buffer.toString().trim();
  }

  String _languageKey(String language) {
    final code =
        language.trim().toLowerCase().replaceAll('_', '-').split('-').first;
    return switch (code) {
      'english' => 'en',
      'hindi' => 'hi',
      'marathi' => 'mr',
      'gujarati' => 'gu',
      'punjabi' => 'pa',
      'tamil' => 'ta',
      'telugu' => 'te',
      'kannada' => 'kn',
      _ => code.isEmpty ? 'en' : code,
    };
  }

  String _uiText(
    String key,
    String language, [
    Map<String, String> params = const {},
  ]) {
    final lang = _languageKey(language);
    final map = _screenUiTranslations[lang] ?? _screenUiTranslations['en']!;
    var text = map[key] ?? _screenUiTranslations['en']![key] ?? key;
    for (final entry in params.entries) {
      text = text.replaceAll('{${entry.key}}', entry.value);
    }
    return text;
  }

  String _soilLabel(String option, String language) {
    return switch (option) {
      'Dry Soil' => _uiText('soil_dry', language),
      'Slight Wet Soil' => _uiText('soil_slight', language),
      'Wet Soil' => _uiText('soil_wet', language),
      'Too Wet' => _uiText('soil_too_wet', language),
      _ => option,
    };
  }

  void _notifyAiUi() {
    _aiSheetNotifier.value++;
  }

  String _assistantUiText(
    String key,
    String language, {
    String field = '',
  }) {
    final translations = _assistantUiTranslations[_languageKey(language)] ??
        _assistantUiTranslations['en']!;
    return translations[key]!.replaceAll('{field}', field);
  }

  Future<void> _openAiAssistantSheet(CropField field, AppState appState) async {
    if (_aiVoiceState == 'idle' || _aiVoiceState == 'error') {
      unawaited(_explainByVoice(field, appState));
    }
    if (!mounted) return;
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) {
        return ValueListenableBuilder<int>(
          valueListenable: _aiSheetNotifier,
          builder: (ctx, _, __) {
            final language = appState.currentLanguage;
            final langCode = _languageKey(language);
            return Container(
              margin: const EdgeInsets.fromLTRB(12, 0, 12, 16),
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(
                color: const Color(0xFF0B1F3A),
                borderRadius: BorderRadius.circular(24),
                border: Border.all(
                  color: const Color(0xFF3B82F6).withValues(alpha: 0.45),
                ),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.35),
                    blurRadius: 24,
                    offset: const Offset(0, 8),
                  ),
                ],
              ),
              child: SafeArea(
                top: false,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const CircleAvatar(
                          radius: 18,
                          backgroundColor: Color(0xFF0A66FF),
                          child: Icon(Icons.graphic_eq_rounded,
                              color: Colors.white, size: 20),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text(
                                'AgriVyaan AI',
                                style: TextStyle(
                                  color: Colors.white,
                                  fontWeight: FontWeight.w800,
                                  fontSize: 16,
                                ),
                              ),
                              Text(
                                _aiVoiceState == 'thinking'
                                    ? _assistantUiText('preparing', language)
                                    : _aiVoiceState == 'speaking'
                                        ? _assistantUiText(
                                            'explaining',
                                            language,
                                            field: field.name,
                                          )
                                        : _aiVoiceState == 'paused'
                                            ? _assistantUiText('paused', language)
                                            : _aiVoiceState == 'error'
                                                ? (_aiVoiceError ??
                                                    _assistantUiText(
                                                      'voice_unavailable',
                                                      language,
                                                    ))
                                                : _assistantUiText(
                                                    'ready',
                                                    language,
                                                  ),
                                style: const TextStyle(
                                  color: Color(0xFF93C5FD),
                                  fontSize: 12,
                                ),
                              ),
                            ],
                          ),
                        ),
                        PopupMenuButton<String>(
                          tooltip: _uiText('change_language', language),
                          initialValue: langCode,
                          onSelected: (code) async {
                            await _stopAllSpeech();
                            appState.setLanguage(code);
                            if (mounted) setState(() {});
                            _notifyAiUi();
                            await _explainByVoice(field, appState);
                          },
                          itemBuilder: (_) => _supportedLanguages
                              .map(
                                (item) => PopupMenuItem<String>(
                                  value: item['code']!,
                                  child: Row(
                                    children: [
                                      if (langCode == item['code'])
                                        const Icon(
                                          Icons.check,
                                          size: 16,
                                          color: Color(0xFF0A66FF),
                                        )
                                      else
                                        const SizedBox(width: 16),
                                      const SizedBox(width: 8),
                                      Text(item['label']!),
                                    ],
                                  ),
                                ),
                              )
                              .toList(),
                          child: Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 8,
                              vertical: 4,
                            ),
                            decoration: BoxDecoration(
                              color: Colors.white.withValues(alpha: 0.12),
                              borderRadius: BorderRadius.circular(10),
                              border: Border.all(
                                color: Colors.white.withValues(alpha: 0.25),
                              ),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                const Icon(
                                  Icons.translate_rounded,
                                  size: 14,
                                  color: Color(0xFF93C5FD),
                                ),
                                const SizedBox(width: 4),
                                Text(
                                  langCode.toUpperCase(),
                                  style: const TextStyle(
                                    color: Colors.white,
                                    fontSize: 11,
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                        IconButton(
                          tooltip: _assistantUiText('close', language),
                          onPressed: () async {
                            await _stopAllSpeech();
                            if (ctx.mounted) Navigator.of(ctx).pop();
                          },
                          icon: const Icon(Icons.close_rounded,
                              color: Colors.white70),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxHeight: 220),
                      child: SingleChildScrollView(
                        child: Text(
                          _explanationText.isEmpty
                              ? _assistantUiText(
                                  'analyzing',
                                  language,
                                  field: field.name,
                                )
                              : _explanationText,
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 13.5,
                            height: 1.45,
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(height: 14),
                    Row(
                      children: [
                        if (_aiVoiceState == 'speaking' ||
                            _aiVoiceState == 'paused') ...[
                          Expanded(
                            child: OutlinedButton.icon(
                              onPressed: () async {
                                if (_aiVoiceState == 'speaking') {
                                  await _player.pause();
                                  if (mounted) {
                                    setState(() => _aiVoiceState = 'paused');
                                    _notifyAiUi();
                                  }
                                } else {
                                  await _player.resume();
                                  if (mounted) {
                                    setState(() => _aiVoiceState = 'speaking');
                                    _notifyAiUi();
                                  }
                                }
                              },
                              icon: Icon(
                                _aiVoiceState == 'speaking'
                                    ? Icons.pause_rounded
                                    : Icons.play_arrow_rounded,
                                size: 18,
                              ),
                              label: Text(_aiVoiceState == 'speaking'
                                  ? _assistantUiText('pause', language)
                                  : _assistantUiText('resume', language)),
                              style: OutlinedButton.styleFrom(
                                foregroundColor: Colors.white,
                                side: const BorderSide(color: Colors.white30),
                              ),
                            ),
                          ),
                          const SizedBox(width: 10),
                        ],
                        Expanded(
                          child: ElevatedButton.icon(
                            onPressed: () async {
                              if (_aiVoiceState == 'speaking' ||
                                  _aiVoiceState == 'paused' ||
                                  _aiVoiceState == 'thinking') {
                                await _stopAllSpeech();
                              } else {
                                await _explainByVoice(field, appState);
                              }
                            },
                            icon: Icon(
                              (_aiVoiceState == 'speaking' ||
                                      _aiVoiceState == 'paused')
                                  ? Icons.stop_rounded
                                  : _aiVoiceState == 'error'
                                      ? Icons.refresh_rounded
                                      : Icons.volume_up_rounded,
                              size: 18,
                            ),
                            label: Text((_aiVoiceState == 'speaking' ||
                                    _aiVoiceState == 'paused')
                                ? _assistantUiText('stop', language)
                                : _aiVoiceState == 'error'
                                    ? _assistantUiText('retry', language)
                                    : _assistantUiText('explain', language)),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: const Color(0xFF0A66FF),
                              foregroundColor: Colors.white,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }

  Future<void> _stopAllSpeech() async {
    _speechGeneration++;
    try {
      await _player.stop();
    } catch (_) {}
    try {
      await _screenChannel.invokeMethod<void>('stopSpeaking');
    } catch (_) {}
    if (mounted) {
      setState(() {
        _speaking = false;
        _aiVoiceState = 'idle';
      });
      _notifyAiUi();
    }
  }

  List<String> _splitIntoTtsChunks(String text, {int maxChars = 450}) {
    final cleaned = text.replaceAll(RegExp(r'\s+'), ' ').trim();
    if (cleaned.length <= maxChars) return [cleaned];
    final sentences = cleaned.split(RegExp(r'(?<=[.!?।])\s+'));
    final chunks = <String>[];
    var current = StringBuffer();
    for (final sentence in sentences) {
      if (sentence.isEmpty) continue;
      if (current.isNotEmpty &&
          current.length + 1 + sentence.length > maxChars) {
        chunks.add(current.toString().trim());
        current = StringBuffer();
      }
      if (sentence.length > maxChars) {
        var remaining = sentence;
        while (remaining.length > maxChars) {
          chunks.add(remaining.substring(0, maxChars).trim());
          remaining = remaining.substring(maxChars).trim();
        }
        if (remaining.isNotEmpty) current.write(remaining);
      } else {
        if (current.isNotEmpty) current.write(' ');
        current.write(sentence);
      }
    }
    if (current.isNotEmpty) chunks.add(current.toString().trim());
    return chunks;
  }

  Future<void> _explainByVoice(CropField field, AppState appState) async {
    debugPrint('[AI] Button tapped for field=${field.name}');
    if (_speaking) {
      await _stopAllSpeech();
      return;
    }
    final generation = ++_speechGeneration;
    debugPrint('[AI] Request started');
    final text = _buildSectionBySectionExplanation(field, appState);
    if (text.trim().isEmpty) {
      setState(() {
        _speaking = false;
        _aiVoiceState = 'error';
        _aiVoiceError = 'Empty AI response.';
      });
      _notifyAiUi();
      return;
    }
    debugPrint('[AI] Response text length=${text.length}');
    setState(() {
      _speaking = true;
      _aiVoiceState = 'thinking';
      _explanationText = text;
      _aiVoiceError = null;
    });
    _notifyAiUi();
    final lang = _languageKey(appState.currentLanguage);
    String spokenText = text;
    if (lang != 'en' && !_explanationTranslations.containsKey(lang)) {
      try {
        spokenText = await _sarvam.translateText(
          text: text,
          sourceLang: 'en',
          targetLang: lang,
        );
        if (!mounted || generation != _speechGeneration) return;
        setState(() => _explanationText = spokenText);
        _notifyAiUi();
      } catch (e) {
        debugPrint('[AI] Translation fallback to English: $e');
      }
    }

    try {
      final chunks = _splitIntoTtsChunks(spokenText);
      debugPrint('[TTS] Requesting Sarvam TTS (lang=$lang, chunks=${chunks.length})');
      for (var i = 0; i < chunks.length; i++) {
        if (!mounted || generation != _speechGeneration) return;
        final audio = await _sarvam
            .textToSpeech(text: chunks[i], languageCode: lang)
            .timeout(const Duration(seconds: 15));
        if (!mounted || generation != _speechGeneration) return;
        if (audio == null || audio.isEmpty) {
          throw const SarvamApiException('Empty audio returned.');
        }
        await _player.setVolume(1.0);
        if (mounted && _aiVoiceState != 'speaking') {
          setState(() => _aiVoiceState = 'speaking');
          _notifyAiUi();
        }
        try {
          final tempFile = File(
            '${Directory.systemTemp.path}/agrivyaan_crop_tts_$i.wav',
          );
          await tempFile.writeAsBytes(audio, flush: true);
          await _player.play(DeviceFileSource(tempFile.path));
        } catch (_) {
          await _player.play(BytesSource(audio, mimeType: 'audio/wav'));
        }
        await _player.onPlayerComplete.first;
      }
      if (!mounted || generation != _speechGeneration) return;
      debugPrint('[TTS] Speech completed');
      setState(() {
        _speaking = false;
        _aiVoiceState = 'idle';
      });
      _notifyAiUi();
      return;
    } catch (e, stack) {
      if (!mounted || generation != _speechGeneration) return;
      debugPrint('[TTS] Sarvam TTS failed ($e)\n$stack');
      final errLower = e.toString().toLowerCase();
      final isLimit = errLower.contains('429') ||
          errLower.contains('limit') ||
          errLower.contains('quota');
      if (isLimit && mounted) {
        setState(() {
          _aiVoiceError = 'Voice API limit reached — using device voice.';
        });
        _notifyAiUi();
      }
      try {
        debugPrint('[TTS] Trying Android native TTS fallback ($lang)');
        final ok = await _screenChannel
            .invokeMethod<bool>('speakText', {
              'text': spokenText,
              'language': lang,
            })
            .timeout(const Duration(seconds: 10));
        if (!mounted || generation != _speechGeneration) return;
        if (ok == true) {
          debugPrint('[TTS] Native Android TTS started');
          setState(() => _aiVoiceState = 'speaking');
          _notifyAiUi();
          final ms = (spokenText.split(RegExp(r'\s+')).length * 360)
              .clamp(2500, 25000);
          Future<void>.delayed(Duration(milliseconds: ms), () {
            if (mounted &&
                generation == _speechGeneration &&
                _aiVoiceState == 'speaking') {
              setState(() {
                _speaking = false;
                _aiVoiceState = 'idle';
              });
              _notifyAiUi();
            }
          });
          return;
        }
      } catch (nativeErr) {
        debugPrint('[TTS] Native TTS fallback error: $nativeErr');
      }
      if (mounted && generation == _speechGeneration) {
        setState(() {
          _speaking = false;
          _aiVoiceState = 'error';
          _aiVoiceError = isLimit
              ? 'Voice API limit reached and device voice is unavailable.'
              : 'Voice playback unavailable. Tap Retry.';
        });
        _notifyAiUi();
      }
    }
  }

  Future<void> _showPrintableReport(
    BuildContext context,
    CropField field,
    List<_DerivedSuggestion> items,
  ) async {
    try {
      final pdf = pw.Document();
      final generatedAt = DateTime.now().toLocal().toString().split('.').first;
      pdf.addPage(
        pw.MultiPage(
          pageFormat: PdfPageFormat.a4,
          margin: const pw.EdgeInsets.fromLTRB(32, 30, 32, 34),
          footer: (context) => pw.Container(
            alignment: pw.Alignment.centerRight,
            padding: const pw.EdgeInsets.only(top: 8),
            decoration: const pw.BoxDecoration(
              border: pw.Border(
                top: pw.BorderSide(color: PdfColors.grey300, width: 0.5),
              ),
            ),
            child: pw.Text(
              'AgriVyaan Crop Health Report  |  Page ${context.pageNumber}',
              style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey600),
            ),
          ),
          build: (_) => [
            pw.Container(
              padding: const pw.EdgeInsets.all(20),
              decoration: const pw.BoxDecoration(
                color: PdfColors.blue900,
                borderRadius: pw.BorderRadius.all(pw.Radius.circular(14)),
              ),
              child: pw.Row(
                crossAxisAlignment: pw.CrossAxisAlignment.center,
                children: [
                  pw.Expanded(
                    child: pw.Column(
                      crossAxisAlignment: pw.CrossAxisAlignment.start,
                      children: [
                        pw.Text(
                          'AGRIVYAAN',
                          style: pw.TextStyle(
                            fontSize: 10,
                            letterSpacing: 1.5,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.lightBlue200,
                          ),
                        ),
                        pw.SizedBox(height: 5),
                        pw.Text(
                          'Crop Health Report',
                          style: pw.TextStyle(
                            fontSize: 22,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.white,
                          ),
                        ),
                        pw.SizedBox(height: 4),
                        pw.Text(
                          'Generated $generatedAt',
                          style: const pw.TextStyle(
                            fontSize: 9,
                            color: PdfColors.blue100,
                          ),
                        ),
                      ],
                    ),
                  ),
                  pw.Container(
                    padding: const pw.EdgeInsets.symmetric(
                      horizontal: 15,
                      vertical: 10,
                    ),
                    decoration: const pw.BoxDecoration(
                      color: PdfColors.white,
                      borderRadius: pw.BorderRadius.all(pw.Radius.circular(10)),
                    ),
                    child: pw.Column(
                      children: [
                        pw.Text(
                          '${field.healthScore}',
                          style: pw.TextStyle(
                            fontSize: 25,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.blue900,
                          ),
                        ),
                        pw.Text(
                          'HEALTH / 100',
                          style: const pw.TextStyle(
                            fontSize: 7,
                            color: PdfColors.grey700,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            pw.SizedBox(height: 18),
            pw.Row(
              children: [
                _reportInfoCard('FIELD', field.name),
                pw.SizedBox(width: 8),
                _reportInfoCard('CROP', field.crop),
                pw.SizedBox(width: 8),
                _reportInfoCard('GROWTH STAGE', field.cropStage),
              ],
            ),
            pw.SizedBox(height: 18),
            pw.Row(
              crossAxisAlignment: pw.CrossAxisAlignment.end,
              children: [
                pw.Expanded(
                  flex: 3,
                  child: pw.Container(
                    padding: const pw.EdgeInsets.all(16),
                    decoration: pw.BoxDecoration(
                      color: PdfColors.blue50,
                      border: pw.Border.all(color: PdfColors.blue100),
                      borderRadius: const pw.BorderRadius.all(
                        pw.Radius.circular(12),
                      ),
                    ),
                    child: pw.Column(
                      crossAxisAlignment: pw.CrossAxisAlignment.start,
                      children: [
                        pw.Text(
                          'Crop health comparison',
                          style: pw.TextStyle(
                            fontSize: 13,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.blue900,
                          ),
                        ),
                        pw.SizedBox(height: 3),
                        pw.Text(
                          'Previous score compared with the current field score',
                          style: const pw.TextStyle(
                            fontSize: 8,
                            color: PdfColors.grey700,
                          ),
                        ),
                        pw.SizedBox(height: 14),
                        pw.Container(
                          height: 112,
                          child: pw.Row(
                            mainAxisAlignment:
                                pw.MainAxisAlignment.spaceEvenly,
                            crossAxisAlignment: pw.CrossAxisAlignment.end,
                            children: [
                              _buildHealthScoreBar(
                                'Previous',
                                field.prevHealthScore,
                                PdfColors.lightBlue400,
                              ),
                              _buildHealthScoreBar(
                                'Current',
                                field.healthScore,
                                PdfColors.blue800,
                              ),
                            ],
                          ),
                        ),
                        pw.SizedBox(height: 8),
                        pw.Text(
                          'Change: ${field.healthScore - field.prevHealthScore >= 0 ? '+' : ''}${field.healthScore - field.prevHealthScore} points',
                          style: pw.TextStyle(
                            fontSize: 9,
                            fontWeight: pw.FontWeight.bold,
                            color: field.healthScore >= field.prevHealthScore
                                ? PdfColors.green800
                                : PdfColors.red800,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                pw.SizedBox(width: 10),
                pw.Expanded(
                  flex: 2,
                  child: pw.Container(
                    padding: const pw.EdgeInsets.all(14),
                    decoration: pw.BoxDecoration(
                      color: PdfColors.grey100,
                      borderRadius: const pw.BorderRadius.all(
                        pw.Radius.circular(12),
                      ),
                    ),
                    child: pw.Column(
                      crossAxisAlignment: pw.CrossAxisAlignment.start,
                      children: [
                        pw.Text(
                          'FIELD SNAPSHOT',
                          style: pw.TextStyle(
                            fontSize: 9,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.blue900,
                          ),
                        ),
                        pw.SizedBox(height: 10),
                        _reportSnapshotRow('Moisture', field.moistureStatus),
                        pw.SizedBox(height: 8),
                        _reportSnapshotRow('Last scan', field.lastScanDate),
                        pw.SizedBox(height: 8),
                        _reportSnapshotRow(
                          'Active alerts',
                          '${field.activeAlerts.length}',
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
            pw.SizedBox(height: 22),
            pw.Row(
              children: [
                pw.Container(
                  width: 4,
                  height: 18,
                  decoration: const pw.BoxDecoration(
                    color: PdfColors.blue600,
                    borderRadius: pw.BorderRadius.all(pw.Radius.circular(2)),
                  ),
                ),
                pw.SizedBox(width: 8),
                pw.Text(
                  'Recommendations for this crop',
                  style: pw.TextStyle(
                    fontSize: 15,
                    fontWeight: pw.FontWeight.bold,
                    color: PdfColors.blue900,
                  ),
                ),
              ],
            ),
            pw.SizedBox(height: 5),
            pw.Text(
              'Review these suggestions alongside field conditions and local agricultural guidance.',
              style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey700),
            ),
            pw.SizedBox(height: 12),
            if (items.isEmpty)
              pw.Container(
                padding: const pw.EdgeInsets.all(14),
                decoration: pw.BoxDecoration(
                  color: PdfColors.green50,
                  border: pw.Border.all(color: PdfColors.green200),
                  borderRadius: const pw.BorderRadius.all(
                    pw.Radius.circular(10),
                  ),
                ),
                child: pw.Text(
                  'No active suggestions at this time. Continue monitoring the crop.',
                  style: const pw.TextStyle(
                    fontSize: 10,
                    color: PdfColors.green900,
                  ),
                ),
              )
            else
              ...items.map((suggestion) {
                final priority = suggestion.priority.toLowerCase();
                final priorityColor = priority == 'high'
                    ? PdfColors.red700
                    : priority == 'medium'
                    ? PdfColors.orange700
                    : PdfColors.blue700;
                final priorityBackground = priority == 'high'
                    ? PdfColors.red50
                    : priority == 'medium'
                    ? PdfColors.orange50
                    : PdfColors.blue50;
                return pw.Container(
                  margin: const pw.EdgeInsets.only(bottom: 9),
                  padding: const pw.EdgeInsets.all(12),
                  decoration: pw.BoxDecoration(
                    color: PdfColors.white,
                    border: pw.Border.all(color: PdfColors.grey300),
                    borderRadius: const pw.BorderRadius.all(
                      pw.Radius.circular(10),
                    ),
                  ),
                  child: pw.Row(
                    crossAxisAlignment: pw.CrossAxisAlignment.start,
                    children: [
                      pw.Container(
                        width: 4,
                        height: 36,
                        decoration: pw.BoxDecoration(
                          color: priorityColor,
                          borderRadius: const pw.BorderRadius.all(
                            pw.Radius.circular(2),
                          ),
                        ),
                      ),
                      pw.SizedBox(width: 10),
                      pw.Expanded(
                        child: pw.Column(
                          crossAxisAlignment: pw.CrossAxisAlignment.start,
                          children: [
                            pw.Text(
                              suggestion.title,
                              style: pw.TextStyle(
                                fontSize: 10,
                                fontWeight: pw.FontWeight.bold,
                                color: PdfColors.blue900,
                              ),
                            ),
                            pw.SizedBox(height: 4),
                            pw.Text(
                              suggestion.detail,
                              style: const pw.TextStyle(
                                fontSize: 9,
                                color: PdfColors.grey800,
                                lineSpacing: 2,
                              ),
                            ),
                          ],
                        ),
                      ),
                      pw.SizedBox(width: 8),
                      pw.Container(
                        padding: const pw.EdgeInsets.symmetric(
                          horizontal: 7,
                          vertical: 4,
                        ),
                        decoration: pw.BoxDecoration(
                          color: priorityBackground,
                          borderRadius: const pw.BorderRadius.all(
                            pw.Radius.circular(8),
                          ),
                        ),
                        child: pw.Text(
                          priority.toUpperCase(),
                          style: pw.TextStyle(
                            fontSize: 7,
                            fontWeight: pw.FontWeight.bold,
                            color: priorityColor,
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              }),
            pw.SizedBox(height: 8),
            pw.Text(
              'This report is based on the crop and field information currently available in AgriVyaan.',
              style: const pw.TextStyle(
                fontSize: 8,
                color: PdfColors.grey600,
              ),
            ),
          ],
        ),
      );

      final pdfBytes = await pdf.save();
      final tempDir = await getTemporaryDirectory();
      final safeFieldName = field.name.replaceAll(
        RegExp(r'[^A-Za-z0-9_-]'),
        '_',
      );
      final file = File(
        '${tempDir.path}/agrivyaan_crop_health_$safeFieldName.pdf',
      );
      await file.writeAsBytes(pdfBytes, flush: true);
      if (!context.mounted) return;
      await Share.shareXFiles(
        [XFile(file.path, mimeType: 'application/pdf')],
        subject: 'Crop Health Report - ${field.name}',
      );
    } on Exception catch (e) {
      if (!context.mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Could not create or share the report: $e')),
      );
    }
  }

  pw.Widget _reportInfoCard(String label, String value) {
    return pw.Expanded(
      child: pw.Container(
        padding: const pw.EdgeInsets.symmetric(horizontal: 10, vertical: 9),
        decoration: pw.BoxDecoration(
          color: PdfColors.grey100,
          borderRadius: const pw.BorderRadius.all(pw.Radius.circular(9)),
        ),
        child: pw.Column(
          crossAxisAlignment: pw.CrossAxisAlignment.start,
          children: [
            pw.Text(
              label,
              style: const pw.TextStyle(fontSize: 7, color: PdfColors.grey600),
            ),
            pw.SizedBox(height: 4),
            pw.Text(
              value,
              maxLines: 1,
              overflow: pw.TextOverflow.clip,
              style: pw.TextStyle(
                fontSize: 9,
                fontWeight: pw.FontWeight.bold,
                color: PdfColors.blue900,
              ),
            ),
          ],
        ),
      ),
    );
  }

  pw.Widget _reportSnapshotRow(String label, String value) {
    return pw.Column(
      crossAxisAlignment: pw.CrossAxisAlignment.start,
      children: [
        pw.Text(
          label,
          style: const pw.TextStyle(fontSize: 7, color: PdfColors.grey600),
        ),
        pw.Text(
          value,
          style: pw.TextStyle(
            fontSize: 9,
            fontWeight: pw.FontWeight.bold,
            color: PdfColors.grey900,
          ),
        ),
      ],
    );
  }

  pw.Widget _buildHealthScoreBar(String label, int score, PdfColor color) {
    final normalizedScore = score.clamp(0, 100);
    final barHeight = (normalizedScore / 100 * 72).toDouble();
    return pw.Column(
      mainAxisAlignment: pw.MainAxisAlignment.end,
      children: [
        pw.Text(
          '$score',
          style: pw.TextStyle(
            fontSize: 10,
            fontWeight: pw.FontWeight.bold,
            color: PdfColors.blue900,
          ),
        ),
        pw.SizedBox(height: 4),
        pw.Container(
          width: 48,
          height: barHeight < 2 ? 2 : barHeight,
          decoration: pw.BoxDecoration(
            color: color,
            borderRadius: const pw.BorderRadius.vertical(
              top: pw.Radius.circular(5),
            ),
          ),
        ),
        pw.SizedBox(height: 6),
        pw.Text(
          label,
          style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey700),
        ),
      ],
    );
  }
}

enum ZoneAction { water, spray, drain, watch, ok }

class _ZoneView {
  final String name;
  final double moisture;
  final ZoneAction action;
  final Color color;
  final String message;
  const _ZoneView({
    required this.name,
    required this.moisture,
    required this.action,
    required this.color,
    required this.message,
  });
  String get actionLabel {
    switch (action) {
      case ZoneAction.water:
        return 'Water';
      case ZoneAction.spray:
        return 'Pest/Check';
      case ZoneAction.drain:
        return 'Drain';
      case ZoneAction.watch:
        return 'Watch';
      case ZoneAction.ok:
        return 'Healthy';
    }
  }
}

class _DerivedSuggestion {
  final String title;
  final String detail;
  final String priority;
  final IconData icon;
  const _DerivedSuggestion({
    required this.title,
    required this.detail,
    required this.priority,
    required this.icon,
  });
}

class _LegendDot extends StatelessWidget {
  final Color color;
  final String label;
  const _LegendDot({required this.color, required this.label});
  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Container(
        width: 10,
        height: 10,
        decoration: BoxDecoration(color: color, shape: BoxShape.circle),
      ),
      const SizedBox(width: 6),
      Text(
        label,
        style: const TextStyle(fontSize: 12, color: Color(0xFF5B6B82)),
      ),
    ],
  );
}
