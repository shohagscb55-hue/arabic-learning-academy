export const CATEGORY_BN: Record<string, string> = {
  vocabulary: "শব্দভান্ডার",
  grammar: "ব্যাকরণ",
  listening: "শোনা",
  speaking: "বলা",
  revision: "রিভিশন",
  writing: "লেখা (টাইপিং)",
};

export const LEVEL_BN: Record<string, string> = {
  beginner: "প্রাথমিক",
  intermediate: "মধ্যম",
  advanced: "উচ্চতর",
};

export const STATUS_BN: Record<string, string> = {
  not_started: "শুরু হয়নি",
  in_progress: "চলছে",
  completed: "সম্পন্ন",
};

export const TOPIC_BN: Record<string, string> = {
  alphabet: "বর্ণমালা", harakat: "হরকত", pronunciation: "উচ্চারণ", numbers: "সংখ্যা", days: "দিন",
  demonstratives: "ইঙ্গিতবাচক শব্দ", questions: "প্রশ্ন", "definite-article": "নির্দিষ্টবাচক আল", gender: "লিঙ্গ",
  prepositions: "অব্যয়", idafa: "ইদাফা", pronouns: "সর্বনাম", "nominal-sentence": "নামবাচক বাক্য", verbs: "ক্রিয়া",
  greetings: "অভিবাদন", introduction: "পরিচয়", shopping: "কেনাকাটা", restaurant: "রেস্টুরেন্ট", transport: "যাতায়াত",
  workplace: "কর্মস্থল", manager: "ম্যানেজার", customer: "কাস্টমার", colleague: "সহকর্মী", appointment: "অ্যাপয়েন্টমেন্ট",
  directions: "পথনির্দেশ", emergency: "জরুরি", courtesy: "ভদ্রতা", family: "পরিবার", home: "বাসা", food: "খাবার",
  travel: "ভ্রমণ", social: "সামাজিকতা", vocab: "শব্দ",
};

export const topicBn = (t: string) => TOPIC_BN[t] ?? t;

const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
export const bnNum = (n: number | string) => String(n).replace(/\d/g, (d) => BN_DIGITS[Number(d)]);
