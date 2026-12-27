/** The publications, in one place: each has its own page (/[lang]/publications/<id>/), which the home page links to. */
export interface Publication {
  id: string;
  title: { en: string; he: string };
  authors: string;
  description: { en: string; he: string };
  thumbnail: string;
  /** The English edition's cover, when it differs; English pages show it. */
  thumbnailEn?: string;
  /** The PDF; Hebrew when an English one exists as well. */
  pdf: string;
  pdfEn?: string;
  externalLink?: string;
  articleLink: string;
  year: string;
}

export const publications: Publication[] = [
  {
    id: 'mosaic-model',
    title: {
      en: 'The MOSAIC Model',
      he: 'מודל מוזאיק',
    },
    authors: 'Daniel Schreiber, Niv Shapira',
    description: {
      en: 'A policy framework for redistributing AI-generated capital windfalls through a Negative Income Tax. The model proposes two low-friction funding channels: Dynamic VAT (indexed to AI deflation) and Ring-fencing (earmarking corporate tax and capital gains above pre-AI trends). Israeli calibration shows these can finance a poverty-ending floor of ~6,750 NIS/month per adult-equivalent, with the capital windfall potentially enabling a Universal High Income.',
      he: 'מסגרת מדיניות לחלוקה מחדש של רווחי הון שנוצרו על ידי בינה מלאכותית באמצעות מס הכנסה שלילי. המודל מציע שני ערוצי מימון: מע"מ דינמי (צמוד לדפלציה של AI) והקצאה ייעודית (מס חברות ורווחי הון מעל מגמות טרום-AI). כיול ישראלי מראה שערוצים אלה יכולים לממן רצפה המסיימת עוני של כ-6,750 ש"ח/חודש למבוגר שקול, כאשר רווחי ההון עשויים לאפשר הכנסה גבוהה אוניברסלית.',
    },
    thumbnail: '/publications/mosaic-model-thumbnail.jpeg',
    pdf: '/publications/mosaic-model.pdf',
    externalLink: 'https://mosaic-ai-policy-institute.github.io/mosaic-model/',
    articleLink: 'https://www.mosaic.org.il/model',
    year: '2026',
  },
  {
    id: 'mosaic-ai-infra',
    title: {
      en: 'AI as National Infrastructure',
      he: 'בינה מלאכותית כתשתית לאומית',
    },
    authors: 'Niv Shapira, Efrat Behar-Netanel, Gal Levant',
    description: {
      en: 'AI infrastructure is the "arms race of the 21st century." Despite high global AI rankings, Israel ranks low in physical infrastructure, data, and governance layers. This paper proposes investing in sovereign data centers for sensitive needs, forging partnerships with the US, Abraham Accords nations, and Europe for infrastructure access, and supporting energy needs through regional storage and production facilities near data centers.',
      he: 'תשתיות AI הן "מרוץ החימוש של המאה ה-21". למרות דירוגים גבוהים במדדי AI, ישראל מדורגת במקומות נמוכים בתשתית הפיזית, הנתונים והמשילות. המסמך מציע השקעה במרכזי נתונים ריבוניים לצרכים רגישים, יצירת שיתופי פעולה עם ארה"ב, מדינות הסכמי אברהם ואירופה לגישה לתשתיות, ותמיכה אנרגטית באמצעות מתקני אגירה וייצור סמוך למרכזי נתונים.',
    },
    thumbnail: '/publications/mosaic-ai-infra-thumbnail.jpeg',
    thumbnailEn: '/publications/mosaic-ai-infra-en-thumbnail.jpeg',
    pdf: '/publications/mosaic-ai-infra.pdf',
    pdfEn: '/publications/mosaic-ai-infra-en.pdf',
    articleLink: 'https://www.mosaic.org.il/post/%D7%91%D7%99%D7%A0%D7%94-%D7%9E%D7%9C%D7%90%D7%9B%D7%95%D7%AA%D7%99%D7%AA-%D7%9B%D7%AA%D7%A9%D7%AA%D7%99%D7%AA-%D7%9C%D7%90%D7%95%D7%9E%D7%99%D7%AA',
    year: '2025',
  },
];

/** The cover to show in a language: the English edition's on English pages, when there is one. */
export const coverOf = (p: Publication, lang: 'en' | 'he'): string => (lang === 'en' && p.thumbnailEn) || p.thumbnail;
