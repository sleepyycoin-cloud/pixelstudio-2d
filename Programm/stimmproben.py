"""Stimmen als Beschreibung. Eigene Stimme: einfach eine Zeile ergänzen."""
from produktion import HOME
PROFILES = {
    'Hamburg · rau': 'Adult male German voice with a strong urban Hamburg accent, deep bass, rough raspy and smoky texture, gruff, gritty low register, sharply stressed consonants and confident streetwise delivery. Punchy rhythmic spoken German with short pauses, no singing, no music, no shouting. Dry studio recording.',
    'Fränkisch · markant': 'German male voice, mid thirties, deep slightly nasal and gravelly with a broad Middle Franconian accent from northern Bavaria. Relaxed spontaneous colloquial delivery, slightly drawn out vowels and dry humor with a sudden emphatic rise on the question. Natural, close microphone, German speech only, no music.',
    'Jonas · neugierig': 'German male narrator in his late twenties. Native German, clear warm slightly raspy low voice, conversational, curious and expressive, energetic short documentary delivery. No background music.',
    'Mira · lebendig': 'Native German female narrator, young adult, clear bright medium-high register. Quick and playful conversational delivery, a knowing smile, engaging and curious. Clean close-mic audio, no music.',
    'Ben · tiefe Doku': 'Native German male documentary narrator, mature, deep resonant baritone, dark smooth timbre, calm and precise, subtle suspense, articulate consonants, steady tempo, studio recording without music.',
    'Lea · ruhig': 'Adult native German woman with a soft low alto voice, warm and reassuring. Relaxed, intimate podcast style, natural rhythm, measured clear pronunciation. Dry recording, no music.',
}
SAMPLE='Hör mal genau hin. Warum zischt Sprudel eigentlich beim Öffnen?'
def audio_path(name):
    return HOME/'Stimmproben'/(name.replace(' · ',' - ')+'.wav')
