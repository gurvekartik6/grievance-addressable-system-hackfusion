"""Fixed prompts only. No caller content or codes in the synthesis cache."""
import unicodedata

# Welcome, retry, new code, temporary failure, no answer
GREETINGS = {
    'en': 'Welcome to Jan Sahayak.',
    'hi': 'जन सहायक में आपका स्वागत है।',
    'mr': 'जन सहाय्यकमध्ये आपले स्वागत आहे.',
    'gu': 'જન સહાયકમાં આપનું સ્વાગત છે.',
    'te': 'జన సహాయక్ కు స్వాగతం.',
}

PROMPTS = {
    'en': (
        'Welcome to Jan Sahayak. After the tone, say the six digits of your portal call code, one digit at a time.',
        'I could not verify that. After the tone, say all six digits again, one at a time.',
        'Please get a new call code from your citizen profile and call again.',
        'The service is temporarily unavailable. Please try again later.',
        'I could not hear a complete answer. Please call again.'),
    'hi': (
        'जन सहायक में आपका स्वागत है। बीप के बाद प्रोफ़ाइल का छह अंकों वाला कॉल कोड एक एक अंक बोलें।',
        'पुष्टि नहीं हुई। बीप के बाद छह अंक फिर से एक एक करके बोलें।',
        'कृपया अपनी प्रोफ़ाइल से नया कॉल कोड लेकर फिर कॉल करें।',
        'सेवा अभी उपलब्ध नहीं है। थोड़ी देर बाद फिर कोशिश करें।',
        'पूरा जवाब सुनाई नहीं दिया। कृपया फिर कॉल करें।'),
    'mr': (
        'जन सहाय्यकमध्ये आपले स्वागत आहे. बीप नंतर प्रोफाइलमधील कॉल कोडचे सहा अंक एक एक करून सांगा.',
        'पडताळणी झाली नाही. बीप नंतर पुन्हा एक एक करून सहा अंक सांगा.',
        'प्रोफाइलमधून नवीन कॉल कोड घेऊन पुन्हा फोन करा.',
        'सेवा सध्या उपलब्ध नाही. थोड्या वेळाने पुन्हा प्रयत्न करा.',
        'पूर्ण उत्तर ऐकू आले नाही. पुन्हा फोन करा.'),
    'gu': (
        'જન સહાયકમાં આપનું સ્વાગત છે. બીપ પછી પ્રોફાઇલના કોલ કોડના છ અંક એક એક કરીને બોલો.',
        'ચકાસણી થઈ નથી. બીપ પછી ફરી છ અંક એક એક કરીને બોલો.',
        'પ્રોફાઇલમાંથી નવો કોલ કોડ લઈને ફરી ફોન કરો.',
        'સેવા હાલમાં ઉપલબ્ધ નથી. થોડી વાર પછી ફરી પ્રયાસ કરો.',
        'પૂરો જવાબ સંભળાયો નથી. ફરી ફોન કરો.'),
    'te': (
        'జన సహాయక్ కు స్వాగతం. బీప్ తర్వాత మీ ప్రొఫైల్ లోని కాల్ కోడ్ ఆరు అంకెలను ఒక్కొక్కటిగా చెప్పండి.',
        'ధృవీకరణ కాలేదు. బీప్ తర్వాత ఆరు అంకెలను మళ్లీ ఒక్కొక్కటిగా చెప్పండి.',
        'మీ ప్రొఫైల్ నుండి కొత్త కాల్ కోడ్ తీసుకుని మళ్లీ కాల్ చేయండి.',
        'సేవ ప్రస్తుతం అందుబాటులో లేదు. తర్వాత మళ్లీ ప్రయత్నించండి.',
        'పూర్తి సమాధానం వినిపించలేదు. మళ్లీ కాల్ చేయండి.'),
}

WORDS = {word: str(i) for line in (
    'zero one two three four five six seven eight nine',
    'शून्य एक दो तीन चार पांच छह सात आठ नौ',
    'शून्य एक दोन तीन चार पाच सहा सात आठ नऊ',
    'શૂન્ય એક બે ત્રણ ચાર પાંચ છ સાત આઠ નવ',
    'సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది',
) for i, word in enumerate(line.split())}
WORDS.update({'oh':'0', 'पाँच':'5', 'छः':'6', 'नऊ':'9'})


def digits(text):
    clean = ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else
                    ' ' if c in '-.,।!' else c for c in text.casefold())
    value = ''.join(WORDS.get(word, word) for word in clean.split())
    return value if len(value) == 6 and value.isascii() and value.isdecimal() else ''
