// Dev-only stress datasets for /break-ui on the Leads screen.
// Never imported in production builds (gated behind import.meta.env.DEV).

const MODE_KEY = "dssc.dev.leadsData";
export const STRESS_MODES = [
  { key: "demo", label: "Demo" },
  { key: "worst", label: "Worst case" },
  { key: "empty", label: "Empty" },
  { key: "one", label: "One" },
  { key: "huge", label: "1,284 rows" },
];
const VALID_MODES = new Set(STRESS_MODES.map((m) => m.key));

export function readStressMode(search = typeof window !== "undefined" ? window.location.search : "") {
  if (!import.meta.env.DEV) return "demo";
  try {
    const param = new URLSearchParams(search).get("data");
    if (param && VALID_MODES.has(param)) return param;
    const saved = sessionStorage.getItem(MODE_KEY);
    if (saved && VALID_MODES.has(saved)) return saved;
  } catch { /* ignore */ }
  return "demo";
}

export function writeStressMode(mode) {
  if (!import.meta.env.DEV) return;
  try {
    if (!mode || mode === "demo") sessionStorage.removeItem(MODE_KEY);
    else sessionStorage.setItem(MODE_KEY, mode);
  } catch { /* ignore */ }
}

const LONG_ACCIDENT_DESC =
  "On December 14 around 6:45 PM I was stopped at the red light on Route 4 Eastbound near the Hackensack River Bridge when a commercial delivery box truck rear-ended my vehicle at highway speed, pushing my car into the SUV ahead of me. " +
  "Paramédicos and Hackensack PD responded; report #2026-HP-0094812 was filed at the scene. I was transported to Hackensack University Medical Center ER with cervical and lumbar pain, numbness in my left hand, and a concussion. " +
  "Follow-up MRI at New Jersey Imaging Network showed C5-C6 and L4-L5 disc herniations. My auto insurer (Progressive policy #948102344-08) opened PIP claim #26-4418902, and the commercial carrier sent an adjuster letter asking for a recorded statement — I did not give one yet. " +
  "Attached below are my driver's license, insurance declaration page, ER discharge paperwork, and initial physical therapy bills from Bergen Spine & Rehab Center. Please confirm if you also need the towing invoice from Interstate Recovery LLC and the body shop total-loss estimate.";

const STAFF = [
  { id: 801, name: "Christopher Alexander Montgomery III" },
  { id: 802, name: "Aleksandra Wiśniewska-Kowalczyk" },
  { id: 803, name: "Đặng Thị Ngọc Hân" },
  { id: 804, name: "Jo" },
  { id: 805, name: "🦊 Fox" },
  { id: 806, name: "👩🏽‍💻 Priya" },
];

const WORST_LEADS = [
  {
    id: 90001,
    lead_number: "LB-2026-NJ-00409872-INTAKE-PI",
    first_name: "Aleksandra",
    last_name: "Wiśniewska-Kowalczyk",
    name: "Aleksandra Wiśniewska-Kowalczyk",
    phone: "+12015550199",
    status: "open",
    assigned_user: STAFF[0],
    assigned_name: "Bartholomew Fitzgerald-Montgomery III",
    created_at: "2026-12-21T16:10:00Z",
    conversation_id: 91001,
    conversation_phone: "+19735550142",
    conversations: [
      { id: 91001, phone: "+19735550142", sms_opted_out: false, last_message_at: "2025-12-31T23:30:00-08:00" },
      { id: 910011, phone: "+12015550199", sms_opted_out: false, last_message_at: "2026-12-19T14:20:00Z" },
      { id: 910012, phone: "+15515550177", sms_opted_out: true, last_message_at: "2026-12-15T11:05:00Z" },
      { id: 910013, phone: "+48600123456", sms_opted_out: false, last_message_at: "2026-12-10T09:00:00Z" },
    ],
    phone_note: null,
    last_message_at: "2025-12-31T23:30:00-08:00",
    last_message: {
      content: "Sent https://example.com/workspaces/dss-intake/claims/q3-launch/docs/9f8e7d6c5b4a?tab=medical-records&filter=unresolved",
      timestamp: "2025-12-31T23:30:00-08:00",
      inbound: true,
    },
    sms_opted_out: false,
    source: "lawbase",
    lead_type: "MOTOR VEHICLE ACCIDENT / COMMERCIAL",
    lb_status: "Awaiting Medical Authorization & Review",
    language: "Polish / English (Certified Interpreter)",
  },
  {
    id: 90002,
    lead_number: "4088",
    first_name: "Christopher Alexander",
    last_name: "Montgomery III",
    name: "Christopher Alexander Montgomery III",
    phone: "+12015550182",
    status: "open",
    assigned_user: STAFF[2],
    assigned_name: "Đặng Thị Ngọc Hân",
    created_at: "2026-12-20T14:00:00Z",
    conversation_id: 91002,
    conversation_phone: "+12015550182",
    conversations: [{ id: 91002, phone: "+12015550182", sms_opted_out: true, last_message_at: "2026-12-27T18:10:00Z" }],
    phone_note: null,
    last_message_at: "2026-12-27T18:10:00Z",
    last_message: { content: "STOP", timestamp: "2026-12-27T18:10:00Z", inbound: true },
    sms_opted_out: true,
    source: "lawbase",
    lead_type: "MED MAL",
    lb_status: "In Progress",
    language: "English",
  },
  {
    id: 90003,
    lead_number: "9",
    first_name: "J",
    last_name: null,
    name: "J",
    phone: "+12015550101",
    status: "open",
    assigned_user: STAFF[3],
    assigned_name: "Jo",
    created_at: "2026-12-19T10:30:00Z",
    conversation_id: 91003,
    conversation_phone: "+12015550101",
    conversations: [{ id: 91003, phone: "+12015550101", sms_opted_out: false, last_message_at: "2026-12-28T16:45:00Z" }],
    phone_note: null,
    last_message_at: "2026-12-28T16:45:00Z",
    last_message: { content: "Ok", timestamp: "2026-12-28T16:45:00Z", inbound: true },
    sms_opted_out: false,
    source: "manual",
    lead_type: "AUTO",
    lb_status: "New",
    language: null,
  },
  {
    id: 90004,
    lead_number: "4091",
    first_name: "Đặng Thị",
    last_name: "Ngọc Hân",
    name: "Đặng Thị Ngọc Hân",
    phone: "+12015550191",
    status: "open",
    assigned_user: STAFF[1],
    assigned_name: "Aleksandra Wiśniewska-Kowalczyk",
    created_at: "2026-12-18T11:20:00Z",
    conversation_id: 91004,
    conversation_phone: "+12015550191",
    conversations: [{ id: 91004, phone: "+12015550191", sms_opted_out: false, last_message_at: "2026-12-26T09:15:00Z" }],
    phone_note: null,
    last_message_at: "2026-12-26T09:15:00Z",
    last_message: { content: "Tôi đã gửi giấy phép lái xe và hóa đơn bệnh viện.", timestamp: "2026-12-26T09:15:00Z", inbound: true },
    sms_opted_out: false,
    source: "lawbase",
    lead_type: "PREMISES LIABILITY",
    lb_status: "New",
    language: "Vietnamese",
  },
  {
    id: 90005,
    lead_number: "4092",
    first_name: "نور الهدى",
    last_name: "عبد الرحمن",
    name: "نور الهدى عبد الرحمن",
    phone: "+12015550192",
    status: "open",
    assigned_user: null,
    assigned_name: "Ólafur Darri Ólafsson",
    created_at: "2026-12-17T08:00:00Z",
    conversation_id: 91005,
    conversation_phone: "+12015550192",
    conversations: [{ id: 91005, phone: "+12015550192", sms_opted_out: false, last_message_at: "2026-12-25T15:00:00Z" }],
    phone_note: null,
    last_message_at: "2026-12-25T15:00:00Z",
    last_message: { content: "مرحباً، متى يمكنني التحدث مع المحامي؟", timestamp: "2026-12-25T15:00:00Z", inbound: true },
    sms_opted_out: false,
    source: "lawbase",
    lead_type: "W/C",
    lb_status: "New",
    language: "Arabic",
  },
  {
    id: 90006,
    lead_number: "4093",
    first_name: "王秀英",
    last_name: null,
    name: "王秀英",
    phone: "+12015550193",
    status: "open",
    assigned_user: STAFF[5],
    assigned_name: "👩🏽‍💻 Priya",
    created_at: "2026-12-16T13:40:00Z",
    conversation_id: 91006,
    conversation_phone: "+12015550193",
    conversations: [{ id: 91006, phone: "+12015550193", sms_opted_out: false, last_message_at: "2026-12-24T12:00:00Z" }],
    phone_note: null,
    last_message_at: "2026-12-24T12:00:00Z",
    last_message: { content: "我已经上传了急诊室的病历照片。", timestamp: "2026-12-24T12:00:00Z", inbound: true },
    sms_opted_out: false,
    source: "lawbase",
    lead_type: "FALLDOWN",
    lb_status: "In Progress",
    language: "Mandarin",
  },
  {
    id: 90007,
    lead_number: "4094",
    first_name: "🦊 Fox",
    last_name: "<script>alert(1)</script> &amp; **bold**",
    name: "🦊 Fox <script>alert(1)</script> &amp; **bold**",
    phone: "+12015550194",
    status: "open",
    assigned_user: STAFF[4],
    assigned_name: "🦊 Fox",
    created_at: "2026-12-15T19:00:00Z",
    conversation_id: 91007,
    conversation_phone: "+12015550194",
    conversations: [{ id: 91007, phone: "+12015550194", sms_opted_out: false, last_message_at: "2026-12-23T19:05:00Z" }],
    phone_note: null,
    last_message_at: "2026-12-23T19:05:00Z",
    last_message: { content: "<b>Not HTML</b> &amp; **not markdown**", timestamp: "2026-12-23T19:05:00Z", inbound: false },
    sms_opted_out: false,
    source: "manual",
    lead_type: "AUTO",
    lb_status: "New",
    language: null,
  },
  {
    id: 90008,
    lead_number: "M-2026-CONFLICT-001",
    first_name: null,
    last_name: null,
    name: null,
    phone: "+12015550188",
    status: "open",
    assigned_user: null,
    assigned_name: null,
    created_at: "2026-12-14T09:10:00Z",
    conversation_id: null,
    conversation_phone: null,
    conversations: [],
    phone_note: "This number already has a conversation linked to lead LB-2026-NJ-00409872-INTAKE-PI.",
    last_message_at: null,
    last_message: null,
    sms_opted_out: false,
    source: "manual",
    lead_type: null,
    lb_status: null,
    language: null,
  },
  {
    id: 90009,
    lead_number: "Benachrichtigungseinstellungen",
    first_name: "bartholomew.fitzgerald@northwind-industries-holdings.example.com",
    last_name: null,
    name: "bartholomew.fitzgerald@northwind-industries-holdings.example.com",
    phone: "+12015550195",
    status: "open",
    assigned_user: null,
    assigned_name: "  Sam   Lee ",
    created_at: "2026-12-12T17:45:00Z",
    conversation_id: 91009,
    conversation_phone: "+12015550195",
    conversations: [{ id: 91009, phone: "+12015550195", sms_opted_out: false, last_message_at: "2026-12-22T17:45:00Z" }],
    phone_note: null,
    last_message_at: "2026-12-22T17:45:00Z",
    last_message: { content: "bartholomew.fitzgerald@northwind-industries-holdings.example.com", timestamp: "2026-12-22T17:45:00Z", inbound: true },
    sms_opted_out: false,
    source: "lawbase",
    lead_type: "Benachrichtigungseinstellungen",
    lb_status: "Invitation expired 12 days ago",
    language: null,
  },
  {
    id: 90010,
    lead_number: "4095",
    first_name: "Seán",
    last_name: "O'Brien-Ó Súilleabháin",
    name: "Seán O'Brien-Ó Súilleabháin",
    phone: null,
    status: "open",
    assigned_user: null,
    assigned_name: "dana",
    created_at: "2026-12-10T10:00:00Z",
    conversation_id: null,
    conversation_phone: null,
    conversations: [],
    phone_note: null,
    last_message_at: null,
    last_message: null,
    sms_opted_out: false,
    source: "manual",
    lead_type: "AUTO",
    lb_status: "New",
    language: null,
  },
  {
    id: 90011,
    lead_number: "4096",
    first_name: "María José",
    last_name: "de la Cruz y Fernández",
    name: "María José de la Cruz y Fernández",
    phone: "+12015550196",
    status: "signed",
    assigned_user: null,
    assigned_name: null,
    created_at: "2026-11-01T10:00:00Z",
    conversation_id: 91011,
    conversation_phone: "+12015550196",
    conversations: [{ id: 91011, phone: "+12015550196", sms_opted_out: false, last_message_at: "2026-11-15T10:00:00Z" }],
    phone_note: null,
    last_message_at: "2026-11-15T10:00:00Z",
    last_message: { content: "Line one\nLine two\nLine three", timestamp: "2026-11-15T10:00:00Z", inbound: true },
    sms_opted_out: false,
    source: "lawbase",
    lead_type: "FALLDOWN",
    lb_status: "Accepted",
    language: "Spanish",
  },
  {
    id: 90012,
    lead_number: "4097",
    first_name: "María José",
    last_name: "de la Cruz y Fernández",
    name: "María José de la Cruz y Fernández",
    phone: "+12015550197",
    status: "closed",
    assigned_user: null,
    assigned_name: null,
    created_at: "1970-01-01T00:00:00Z",
    conversation_id: 91012,
    conversation_phone: "+12015550197",
    conversations: [{ id: 91012, phone: "+12015550197", sms_opted_out: false, last_message_at: null }],
    phone_note: null,
    last_message_at: null,
    last_message: null,
    sms_opted_out: false,
    source: "lawbase",
    lead_type: "AUTO",
    lb_status: "Closed",
    language: null,
  },
];

function buildWorstMessages(convId) {
  if (convId === 91003) {
    return [
      {
        id: 92099,
        content: "Ok",
        timestamp: "2026-12-28T16:45:00Z",
        sender_id: null,
        sender_user: null,
        channel: "sms",
        message_type: "text",
        sms_status: "received",
        sms_error: null,
      },
    ];
  }
  return [
    {
      id: 92001,
      content: "Uploaded from initial intake: 1970 epoch timestamp check.",
      timestamp: "1970-01-01T00:00:00Z",
      sender_id: null,
      sender_user: null,
      channel: "portal",
      message_type: "file_upload",
      sms_status: null,
      sms_error: null,
    },
    {
      id: 92002,
      content: "Please upload: Q3 Police Accident Report, Insurance Declaration Page, Driver's License. Secure link, valid until Dec 31: https://example.com/u/cQkqdvCoPqK5_BirsxJ3hsfN2M0UWTEE_long_token_variant",
      timestamp: "2025-12-31T23:30:00-08:00",
      sender_id: 801,
      sender_user: { id: 801, name: "Christopher Alexander Montgomery III", role: "lawyer" },
      channel: "sms",
      message_type: "file_request",
      sms_status: "failed",
      sms_error: "Unable to create record: carrier blocked link https://example.com/twilio/errors/30007?account=AC00000000000000000000000000000000&code=30007",
    },
    {
      id: 92003,
      content: "Hi — checking emoji initials (🦊 Fox) and unbreakable email: bartholomew.fitzgerald@northwind-industries-holdings.example.com",
      timestamp: "2026-12-27T14:20:00Z",
      sender_id: 805,
      sender_user: { id: 805, name: "🦊 Fox", role: "other" },
      channel: "sms",
      message_type: "text",
      sms_status: "delivered",
      sms_error: null,
    },
    {
      id: 92004,
      content: "Checking ZWJ emoji initials (👩🏽‍💻 Priya) and long URL: https://example.com/workspaces/acme/projects/q3-launch/docs/9f8e7d6c5b4a?tab=comments&filter=unresolved",
      timestamp: "2026-12-27T14:22:00Z",
      sender_id: 806,
      sender_user: { id: 806, name: "👩🏽‍💻 Priya", role: "case manager" },
      channel: "sms",
      message_type: "text",
      sms_status: "sending",
      sms_error: null,
    },
    {
      id: 92005,
      content: `<script>alert(1)</script> &amp; **bold**\n\n${LONG_ACCIDENT_DESC}`,
      timestamp: "2026-12-28T11:15:00Z",
      sender_id: null,
      sender_user: null,
      channel: "sms",
      message_type: "text",
      sms_status: "received",
      sms_error: null,
    },
    {
      id: 92006,
      content: "مرحباً، أرسلت صورة رخصة القيادة وتقرير الشرطة رقم 2026-88412.",
      timestamp: "2026-12-28T15:30:00Z",
      sender_id: null,
      sender_user: null,
      channel: "sms",
      message_type: "text",
      sms_status: "received",
      sms_error: null,
    },
    {
      id: 92007,
      content: "Uploaded Driver's License: IMG_20250914_183022_HDR_portrait_edited_edited.HEIC",
      timestamp: "2027-01-05T14:00:00Z",
      sender_id: null,
      sender_user: null,
      channel: "portal",
      message_type: "file_upload",
      sms_status: null,
      sms_error: null,
    },
  ];
}

function buildWorstFileRequests() {
  return [
    {
      id: 93001,
      direction: "request",
      state: "partly",
      link: "https://example.com/u/9f8e7d6c5b4a4c3d8e2f1a0b9c8d7e6f",
      note: "Please upload these documents before your consultation",
      created_at: "2025-12-31T23:30:00-08:00",
      created_by: "Christopher Alexander Montgomery III",
      sent_status: "failed",
      sent_error: "Twilio 30007: https://example.com/twilio/errors/30007?sid=SM9f8e7d6c5b4a4c3d8e2f1a0b9c8d7e6f",
      expires_at: "2027-01-12T23:59:59Z",
      revoked_at: null,
      completed_at: null,
      open_count: 1284,
      first_opened_at: "2026-12-16T18:00:00Z",
      last_opened_at: "2026-12-28T17:45:00Z",
      items: [
        {
          id: 94001,
          name: "Q3 Police Accident Report — Municipal Precinct #14 (Certified Copy)",
          received_at: "2026-12-21T21:51:00Z",
          template_key: "police_report",
          files: [
            {
              id: 95001,
              item_id: 94001,
              original_name: "Q3 Board Deck — FINAL (revised) v12 [approved by legal].pdf",
              content_type: "application/pdf",
              size_bytes: 1_284_500_000,
              uploaded_at: "2025-12-31T23:30:00-08:00",
              download_count: 0,
              last_downloaded_at: null,
            },
          ],
          reading: {
            id: 96001,
            status: "ready",
            template_key: "police_report",
            template_name: "Police Report",
            reader_name: "Gemini",
            made_up: false,
            matches: false,
            readable: true,
            error: null,
          },
        },
        {
          id: 94002,
          name: "Insurance Declaration Page (Auto + Umbrella Coverage)",
          received_at: "2026-12-21T21:55:00Z",
          template_key: "insurance_dec",
          files: [
            {
              id: 95002,
              item_id: 94002,
              original_name: "IMG_20250914_183022_HDR_portrait_edited_edited.HEIC",
              content_type: "image/heic",
              size_bytes: 0,
              uploaded_at: "2026-12-21T21:55:00Z",
              download_count: 0,
              last_downloaded_at: null,
            },
          ],
          reading: {
            id: 96002,
            status: "failed",
            template_key: "insurance_dec",
            template_name: "Insurance Declaration",
            reader_name: "Gemini",
            made_up: false,
            matches: null,
            readable: null,
            error: "Unsupported HEIC profile in IMG_20250914_183022_HDR_portrait_edited_edited.HEIC (codec_error_extended_dynamic_range_v4)",
          },
        },
        {
          id: 94003,
          name: "Driver's License (Front & Back)",
          received_at: "2026-12-21T21:46:00Z",
          template_key: "drivers_license",
          files: [
            {
              id: 95003,
              item_id: 94003,
              original_name: "drivers_license_front_and_back_scan_2026.jpeg",
              content_type: "image/jpeg",
              size_bytes: 482_100,
              uploaded_at: "2026-12-21T21:46:00Z",
              download_count: 0,
              last_downloaded_at: null,
            },
          ],
          reading: {
            id: 96003,
            status: "confirmed",
            template_key: "drivers_license",
            template_name: "Driver's License",
            reader_name: "Gemini",
            made_up: false,
            matches: true,
            readable: true,
            confirmed_by: "Aleksandra Wiśniewska-Kowalczyk",
          },
        },
        { id: 94004, name: "Emergency Room Discharge Summary", received_at: null, template_key: null, files: [], reading: null },
        { id: 94005, name: "Benachrichtigungseinstellungen", received_at: null, template_key: null, files: [], reading: null },
        { id: 94006, name: "HIPAA Medical Authorization", received_at: null, template_key: null, files: [], reading: null },
        { id: 94007, name: "MRI Radiology Report (Cervical + Lumbar)", received_at: null, template_key: null, files: [], reading: null },
        { id: 94008, name: "Physical Therapy Billing Ledger", received_at: null, template_key: null, files: [], reading: null },
        { id: 94009, name: "Lost Wages Employer Verification", received_at: null, template_key: null, files: [], reading: null },
        { id: 94010, name: "Vehicle Total-Loss Appraisal", received_at: null, template_key: null, files: [], reading: null },
        { id: 94011, name: "Witness Written Statement", received_at: null, template_key: null, files: [], reading: null },
        { id: 94012, name: "Scene Photographs (Original Resolution)", received_at: null, template_key: null, files: [], reading: null },
      ],
      files: [],
      events: [
        { kind: "sent", at: "2025-12-31T23:30:00-08:00", who: "Christopher Alexander Montgomery III", detail: "12 document(s), valid 14 days" },
        { kind: "opened", at: "2026-12-28T17:45:00Z", who: null, detail: "iPhone, 203.0.113.42" },
        { kind: "uploaded", at: "2026-12-21T21:55:00Z", who: null, detail: "IMG_20250914_183022_HDR_portrait_edited_edited.HEIC" },
      ],
    },
    {
      id: 93002,
      direction: "send",
      state: "complete",
      link: "https://example.com/u/send-token-example",
      note: "Retainer agreement packet",
      created_at: "2026-12-16T17:56:00Z",
      created_by: "Đặng Thị Ngọc Hân",
      sent_status: "delivered",
      sent_error: null,
      expires_at: "2026-12-30T17:56:00Z",
      revoked_at: null,
      completed_at: "2026-12-17T10:12:00Z",
      open_count: 1,
      first_opened_at: "2026-12-17T10:10:00Z",
      last_opened_at: "2026-12-17T10:10:00Z",
      items: [],
      files: [
        {
          id: 95101,
          item_id: null,
          original_name: "Retainer_Agreement_2026_Davis_Saperstein_Salomon_Signed_Counterpart_Final_v3.pdf",
          content_type: "application/pdf",
          size_bytes: 2_450_000,
          uploaded_at: "2026-12-16T17:56:00Z",
          download_count: 1284,
          last_downloaded_at: "2026-12-28T12:00:00Z",
        },
      ],
      events: [{ kind: "recipient_downloaded", at: "2026-12-28T12:00:00Z", who: null, detail: "iPhone, 203.0.113.42" }],
    },
    {
      id: 93003,
      direction: "request",
      state: "expired",
      link: "https://example.com/u/expired-token",
      note: null,
      created_at: "2026-11-01T10:00:00Z",
      created_by: "Jo",
      sent_status: "delivered",
      sent_error: null,
      expires_at: "2026-11-08T10:00:00Z",
      revoked_at: null,
      completed_at: null,
      open_count: 0,
      first_opened_at: null,
      last_opened_at: null,
      items: [{ id: 94101, name: "Benachrichtigungseinstellungen", received_at: null, template_key: null, files: [], reading: null }],
      files: [],
      events: [{ kind: "sent", at: "2026-11-01T10:00:00Z", who: "Jo", detail: "1 document(s)" }],
    },
    {
      id: 93004,
      direction: "request",
      state: "revoked",
      link: "https://example.com/u/revoked-token",
      note: null,
      created_at: "2026-12-01T10:00:00Z",
      created_by: "Dana Whitfield",
      sent_status: "delivered",
      sent_error: null,
      expires_at: "2026-12-08T10:00:00Z",
      revoked_at: "2025-12-31T23:30:00-08:00",
      completed_at: null,
      open_count: 2,
      first_opened_at: "2026-12-01T12:00:00Z",
      last_opened_at: "2026-12-02T12:00:00Z",
      items: [{ id: 94102, name: "Photos of injuries", received_at: null, template_key: null, files: [], reading: null }],
      files: [],
      events: [{ kind: "revoked", at: "2025-12-31T23:30:00-08:00", who: "Dana Whitfield", detail: null }],
    },
  ];
}

const ONE_LEAD = [
  {
    id: 90101,
    lead_number: "1001",
    first_name: "Jo",
    last_name: null,
    name: "Jo",
    phone: "+12015550101",
    status: "open",
    assigned_user: STAFF[3],
    assigned_name: "Jo",
    created_at: "2026-12-28T10:00:00Z",
    conversation_id: 91101,
    conversation_phone: "+12015550101",
    conversations: [{ id: 91101, phone: "+12015550101", sms_opted_out: false, last_message_at: "2026-12-28T17:50:00Z" }],
    phone_note: null,
    last_message_at: "2026-12-28T17:50:00Z",
    last_message: { content: "Uploaded Driver's license", timestamp: "2026-12-28T17:50:00Z", inbound: true },
    sms_opted_out: false,
    source: "lawbase",
    lead_type: "AUTO",
    lb_status: "New",
    language: "English",
  },
];

const ONE_MESSAGES = [
  {
    id: 92101,
    content: "Uploaded Driver's license: license.pdf",
    timestamp: "2026-12-28T17:50:00Z",
    sender_id: null,
    sender_user: null,
    channel: "portal",
    message_type: "file_upload",
    sms_status: null,
    sms_error: null,
  },
];

const ONE_REQUESTS = [
  {
    id: 93101,
    direction: "request",
    state: "complete",
    link: "https://example.com/u/one-item",
    note: "Please upload",
    created_at: "2026-12-28T16:00:00Z",
    created_by: "Jo",
    sent_status: "delivered",
    sent_error: null,
    expires_at: "2027-01-04T16:00:00Z",
    revoked_at: null,
    completed_at: "2026-12-28T17:50:00Z",
    open_count: 1,
    first_opened_at: "2026-12-28T17:48:00Z",
    last_opened_at: "2026-12-28T17:48:00Z",
    items: [
      {
        id: 94201,
        name: "Driver's license",
        received_at: "2026-12-28T17:50:00Z",
        template_key: "drivers_license",
        files: [
          {
            id: 95201,
            item_id: 94201,
            original_name: "license.pdf",
            content_type: "application/pdf",
            size_bytes: 142_000,
            uploaded_at: "2026-12-28T17:50:00Z",
            download_count: 1,
            last_downloaded_at: "2026-12-28T17:52:00Z",
          },
        ],
        reading: {
          id: 96201,
          status: "ready",
          template_key: "drivers_license",
          template_name: "Driver's license",
          reader_name: "Gemini",
          made_up: false,
          matches: true,
          readable: true,
          error: null,
        },
      },
    ],
    files: [],
    events: [{ kind: "opened", at: "2026-12-28T17:48:00Z", who: null, detail: "iPhone, 203.0.113.10" }],
  },
];

let cachedHugeLeads = null;
function getHugeLeads() {
  if (cachedHugeLeads) return cachedHugeLeads;
  const firsts = ["Aleksandra", "Marcus", "Grace", "Tomasz", "Priya", "Daniel", "Elena", "Samuel", "Hannah", "Carlos"];
  const lasts = ["Wiśniewska-Kowalczyk", "Bell", "O'Connor", "Nowak", "Natarajan", "Kim", "Reyes", "Patel", "Weiss", "Alvarez"];
  const types = ["AUTO", "W/C", "FALLDOWN", "MED MAL", "PREMISES"];
  const statuses = ["New", "In Progress"];
  const baseTs = Date.UTC(2026, 11, 28, 17, 0, 0);
  cachedHugeLeads = Array.from({ length: 1284 }, (_, idx) => {
    const id = 97000 + idx;
    const convId = 98000 + idx;
    const f = firsts[idx % firsts.length];
    const l = lasts[Math.floor(idx / firsts.length) % lasts.length];
    const ts = new Date(baseTs - idx * 3600_000).toISOString();
    const phone = `+1201555${String(idx % 10000).padStart(4, "0")}`;
    return {
      id,
      lead_number: String(5000 + idx),
      first_name: f,
      last_name: l,
      name: `${f} ${l}`,
      phone,
      status: "open",
      assigned_user: STAFF[idx % STAFF.length],
      assigned_name: STAFF[idx % STAFF.length].name,
      created_at: ts,
      conversation_id: convId,
      conversation_phone: phone,
      conversations: [{ id: convId, phone, sms_opted_out: false, last_message_at: ts }],
      phone_note: null,
      last_message_at: ts,
      last_message: { content: `Follow-up text #${idx + 1} regarding intake paperwork`, timestamp: ts, inbound: idx % 2 === 0 },
      sms_opted_out: false,
      source: "lawbase",
      lead_type: types[idx % types.length],
      lb_status: statuses[idx % statuses.length],
      language: "English",
    };
  });
  return cachedHugeLeads;
}

function buildHugeMessages() {
  const baseTs = Date.UTC(2026, 11, 28, 17, 0, 0);
  return Array.from({ length: 120 }, (_, i) => ({
    id: 99000 + i,
    content: i % 2 === 0 ? `Client message #${i + 1}: checking on my documents.` : `Staff reply #${i + 1}: received, reviewing now.`,
    timestamp: new Date(baseTs - (120 - i) * 600_000).toISOString(),
    sender_id: i % 2 === 0 ? null : 801,
    sender_user: i % 2 === 0 ? null : { id: 801, name: "Christopher Alexander Montgomery III", role: "lawyer" },
    channel: "sms",
    message_type: "text",
    sms_status: i % 2 === 0 ? "received" : "delivered",
    sms_error: null,
  }));
}

function datasetFor(mode) {
  if (mode === "worst") return WORST_LEADS;
  if (mode === "empty") return [];
  if (mode === "one") return ONE_LEAD;
  if (mode === "huge") return getHugeLeads();
  return null;
}

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function sortLeads(items, sort, direction) {
  const dir = direction === "asc" ? 1 : -1;
  const val = (l) => {
    switch (sort) {
      case "lead_number": return l.lead_number || "";
      case "name": return `${l.last_name || ""} ${l.first_name || ""}`.trim();
      case "type": return l.lead_type || "";
      case "status": return l.lb_status || l.status || "";
      case "assigned": return l.assigned_user?.name || l.assigned_name || "";
      case "source": return l.source || "";
      default: return l.created_at || "";
    }
  };
  return [...items].sort((a, b) => {
    const va = val(a);
    const vb = val(b);
    if (!va && !vb) return 0;
    if (!va) return 1;
    if (!vb) return -1;
    return va.localeCompare(vb, undefined, { numeric: sort === "lead_number" }) * dir;
  });
}

// Intercepts Leads-related apiFetch calls when a dev stress mode is active.
// Returns a Response or null (fall through to real backend).
export function maybeServeStressData(path, options = {}) {
  if (!import.meta.env.DEV) return null;
  if (typeof window === "undefined" || !window.location.pathname.startsWith("/leads")) return null;
  const mode = readStressMode();
  if (mode === "demo") return null;

  const method = (options.method || "GET").toUpperCase();
  if (method !== "GET") return null;

  const [pathname, queryString = ""] = path.split("?");
  const params = new URLSearchParams(queryString);
  const all = datasetFor(mode);
  if (!all) return null;

  if (pathname === "/leads") {
    const show = params.get("show") || "active";
    const list = show === "all" ? all : all.filter((l) => l.status === "open");
    return jsonResponse(list);
  }
  if (pathname === "/leads/staff") {
    return jsonResponse(STAFF);
  }
  if (pathname === "/leads/page") {
    const show = params.get("show") || "all";
    const base = show === "all" ? all : all.filter((l) => l.status === "open");
    const q = (params.get("q") || "").trim().toLowerCase();
    const sort = params.get("sort") || "created";
    const direction = params.get("direction") || "desc";
    const offset = Math.max(0, Number(params.get("offset")) || 0);
    const limit = Math.max(1, Math.min(200, Number(params.get("limit")) || 50));
    const matched = q
      ? base.filter((l) => `${l.lead_number} ${l.name || ""} ${l.phone || ""} ${l.assigned_name || ""}`.toLowerCase().includes(q))
      : base;
    const sorted = sortLeads(matched, sort, direction);
    return jsonResponse({ items: sorted.slice(offset, offset + limit), total: sorted.length, offset, limit });
  }
  const leadMatch = /^\/leads\/(\d+)$/.exec(pathname);
  if (leadMatch) {
    const lead = all.find((l) => l.id === Number(leadMatch[1]));
    return lead ? jsonResponse(lead) : jsonResponse({ detail: "Lead not found." }, 404);
  }
  const msgMatch = /^\/conversations\/(\d+)\/messages$/.exec(pathname);
  if (msgMatch) {
    if (mode === "empty") return jsonResponse([]);
    if (mode === "one") return jsonResponse(ONE_MESSAGES);
    if (mode === "huge") return jsonResponse(buildHugeMessages());
    return jsonResponse(buildWorstMessages(Number(msgMatch[1])));
  }
  const reqMatch = /^\/conversations\/(\d+)\/file-requests$/.exec(pathname);
  if (reqMatch) {
    if (mode === "empty") return jsonResponse([]);
    if (mode === "one") return jsonResponse(ONE_REQUESTS);
    if (mode === "huge") return jsonResponse(buildWorstFileRequests());
    return jsonResponse(buildWorstFileRequests());
  }
  return null;
}
