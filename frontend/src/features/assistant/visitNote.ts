export const VISIT_NOTE_CHAT = "/assistant?topic=period-change";

export const NOTE_FIELDS = [
  { key: "change", label: "What changed" },
  { key: "timing", label: "When I noticed it" },
  { key: "impact", label: "How it affected me" },
  { key: "questions", label: "Questions for my doctor" },
] as const;

export type VisitNote = Record<(typeof NOTE_FIELDS)[number]["key"], string>;

const MONTHS_EN = "jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?";
const MONTHS_HI = "जनवरी|फ़रवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|सितम्बर|अक्टूबर|अक्तूबर|नवंबर|नवम्बर|दिसंबर|दिसम्बर";
const TIMING = new RegExp([
  // dates: "2 October", "2nd Oct", "October 2", "since 2/10", "2 tarikh se", "२ अक्टूबर"
  `\\b(?:since|from|on|se)?\\s*\\d{1,2}(?:st|nd|rd|th)?\\s+(?:of\\s+)?(?:${MONTHS_EN})\\b(?:\\s+(?:se|ko))?`,
  `\\b(?:since|from|on)?\\s*(?:${MONTHS_EN})\\s+\\d{1,2}(?:st|nd|rd|th)?\\b`,
  /\b(?:since|from|on)\s+\d{1,2}[/.-]\d{1,2}(?:[/.-]\d{2,4})?\b/.source,
  /\b\d{1,2}\s+(?:tarikh|taarikh)(?:\s+se)?\b/.source,
  `[०-९\\d]{1,2}\\s*(?:${MONTHS_HI})(?:\\s+से)?`,
  /\b(?:since|from)\s+(?:last\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b/.source,
  /\b(?:pichhle|pichle|last|past)\s+(?:\d+|one|two|three|four|do|teen|char|chaar)\s+(?:periods?|cycles?|days?|weeks?|months?|din|hafte|mahine)(?:\s+se)?\b/.source,
  /\b(?:since yesterday|since this morning|this morning|last night|today|yesterday|aaj|kal se)\b/.source,
  /(?:पिछले|पिछली)\s+(?:[०-९\d]+|दो|तीन|चार)\s+(?:पीरियड|माहवारी|दिन|हफ्ते|सप्ताह|महीने)(?:\s+से)?|आज सुबह|आज|कल से/.source,
].join("|"), "iu");
const IMPACT = new RegExp([
  /\b(?:miss(?:ed|ing)?|skip(?:ped|ping)?|chhodni|chhodna)\b.{0,32}\b(?:class|school|college|work|office|kaam)\b/.source,
  /\b(?:class|school|college|work|office|kaam)\b.{0,18}\b(?:miss|chhod|nahi ja)\w*/.source,
  /\b(?:couldn['’]t|could not|can['’]t)\s+(?:sleep|work|go to|attend)\b/.source,
  /\b(?:left|leave|leaving|had to leave)\b.{0,30}\b(?:early|class|school|college|work|office|lecture|practice)\b/.source,
  /\b(?:stayed|stay|staying)\s+(?:at\s+)?home\b|\b(?:took|take|taking)\s+(?:a\s+)?(?:day|days|leave|sick\s+leave)\s+off\b|\bcancel(?:led|ed)?\s+(?:plans|class|work)\b/.source,
  /\b(?:jaldi|beech\s+mein)\s+(?:chhod|nikal|ghar\s+aa)\w*|\bchhutti\s+(?:leni|li|lena)\b/.source,
  /(?:जल्दी|बीच में)\s*(?:छोड़|निकल|घर आ)|छुट्टी (?:लेनी|ली)/.source,
  /(?:क्लास|स्कूल|कॉलेज|काम|दफ़्तर).{0,20}(?:नहीं जा|छोड़|छूट)|नींद नहीं/.source,
].join("|"), "iu");
// Questions often come without a "?" ("doctor ko kya bolu", "should I get a scan").
const QUESTION = new RegExp([
  /^(?:what|how|why|when|where|which|who|should|shall|can|could|is|are|do|does|did|will|would|may|might)\b/.source,
  /^(?:kya|kaise|kyun|kyon|kab|kitna|kitni|kaun|kahan)\b|\bkya\s*$/.source,
  /\bkya\s+(?:karu|karun|karoon|kahun|kahu|lena|leni|lu|loon|karna|karni)\b/.source,
  /\b(?:kaise|kyun|kyon|kab|kitna|kitni|kaun|kahan)\b.{0,30}\b(?:hai|hain|hoga|hogi|karu|karun|chahiye)\s*$/.source,
  /\b(?:bolu|bolun|boloon|batau|bataun|bataoon|puchu|poochu|puchhu|poochhun)\b/.source,
  /^(?:क्या|कैसे|क्यों|कब|कितना|कितनी|कौन|कहाँ)|क्या\s*$|बताऊँ|बताऊं|पूछूँ|पूछूं|बोलूँ|बोलूं|क्या करूँ|क्या करूं/.source,
].join("|"), "iu");
export const isQuestion = (sentence: string) => /[?？]$/.test(sentence) || QUESTION.test(sentence);

const ACKNOWLEDGEMENT = /^(?:ok(?:ay)?|thanks|thank you|got it|haan|theek hai|ठीक है|धन्यवाद)[.!।\s]*$/iu;

export function draftVisitNote(messages: string[]): VisitNote {
  const entries: Record<keyof VisitNote, Set<string>> = {
    change: new Set(), timing: new Set(), impact: new Set(), questions: new Set(),
  };
  for (const message of messages) {
    for (const sentence of message.split(/(?<=[.!?।])\s+|\n+/u).map(text => text.trim())) {
      if (!sentence || ACKNOWLEDGEMENT.test(sentence)) continue;
      if (isQuestion(sentence)) {
        entries.questions.add(sentence);
        continue;
      }
      const timing = sentence.match(TIMING)?.[0];
      if (timing) entries.timing.add(timing);
      if (IMPACT.test(sentence)) entries.impact.add(sentence);
      else entries.change.add(sentence);
    }
  }
  return {
    change: [...entries.change].join("\n"),
    timing: [...entries.timing].join("\n"),
    impact: [...entries.impact].join("\n"),
    questions: [...entries.questions].join("\n"),
  };
}

export function formatVisitNote(note: VisitNote): string {
  return NOTE_FIELDS.filter(({ key }) => note[key].trim())
    .map(({ key, label }) => `${label}\n${note[key].trim()}`).join("\n\n");
}
