# Recording scripts (what the voice owner reads, 3 times)

Process learned on Eligoo, 2026-12-05: the first clone stammered because its reference was read slowly from paper (26% silence). The owner then recorded the same lines several times, talking as to a friend; three clones were built from the takes and the owner picked one blind. That clone (clone C) is the one in use.

## How to record (send this to the voice owner with the script)

- Record the **same script 3 times**, each take in one go. Three separate files are best (take 1, take 2, take 3).
- Talk it, don't read it: as if explaining to a friend across the table, confident and in flow. Stumbles are fine; just carry on.
- Quiet room, no fan, no music, no TV. Phone about one hand away from the mouth. Only one voice in the recording.
- Each take should run about 20-30 seconds. The tool needs at least 8 s of speech and uses the best 13 s.

## Pick the language

Sarvam voices (bulbul) speak: Tamil `ta-IN`, Hindi `hi-IN`, English `en-IN`, Telugu `te-IN`, Kannada `kn-IN`, Malayalam `ml-IN`, Marathi `mr-IN`, Gujarati `gu-IN`, Bengali `bn-IN`, Punjabi `pa-IN`, Odia `od-IN`. Pick the language the reels will be spoken in, with English words mixed in the way the owner really talks. Only Tamil with English (`ta-IN`) has been tested end to end.

Fill `{name}` and `{brand}` and swap the business words for the brand's own (from Brand DNA / Brand Messaging) so the script sounds like the owner's real talk. Keep the questions: a question and its answer teach the clone the up-and-down of a real voice.

### Tamil with English (ta-IN), tested

வணக்கம், நான் {name}, {brand}-ல இருந்து பேசறேன். Daily post போட்டாலும் enquiry வரலையா? Problem content இல்ல, trust தான். நம்ம customers-க்கு என்ன வேணும்னு நமக்கு நல்லா தெரியும், அதனால தான் ஒவ்வொரு வேலையும் சரியா, time-க்கு முடிக்கிறோம். உங்களுக்கு ஏதாவது doubt இருந்தா, தயங்காம call பண்ணுங்க. இத உங்க friend-கிட்டயும் share பண்ணுங்க.

### Hindi with English (hi-IN), untested

नमस्ते, मैं {name} हूँ, {brand} से। रोज़ post करते हो, फिर भी enquiry नहीं आती? Problem content नहीं है, trust है। हम हर customer की बात ध्यान से सुनते हैं, और हर काम सही time पे पूरा करते हैं। कोई भी doubt हो, तो बेझिझक call करो। और ये video अपने friend को भी share करो।

### English, Indian (en-IN), untested

Hi, I'm {name} from {brand}. You post every day, so why don't the enquiries come? It's not the content, it's trust. We listen to every customer properly, and we finish every job right and on time. If you have any doubt at all, just give us a call. And share this with a friend who needs it.

### Any other language

Write the same six beats in that language, the way people speak it (not the written, formal form), with the English business words people really use: greeting with name and brand, the question, the short answer, what we do for customers, the call invite, the share ask. Show it to the owner and let them change any word that does not sound like them before they record.

## The blind-test line

After the three takes are built, every clone speaks the **same** line so the owner compares voices, not words: one line from the brand's own script or tagline, in the chosen language. Pass it with `--sample-lines` to all three builds.
