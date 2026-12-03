
import { useCallback, useEffect, useState, type FormEvent } from "react";
import TelegramAccount, {
  type TelegramUser,
} from "./components/TelegramAccount";
import WebApp from "@twa-dev/sdk";
import {
  Home,
  UserRound,
  ClipboardList,
  Languages,
  Camera,
  CheckCircle2,
  Clock3,
  ArrowRight,
  GraduationCap,
  MapPin,
  Phone,
} from "lucide-react";
import "./App.css";

type Language = "en" | "am" | "ti";
type Page = "home" | "register" | "profile";

const translations = {
  en: {
    welcome: "Welcome to Gete",
    subtitle: "Your Sunday School student portal",
    home: "Home",
    register: "Register",
    profile: "My Profile",
    language: "Language",
    greeting: "Hello",
    overview: "Your student portal",
    status: "Registration status",
    notRegistered: "Not registered",
    statusText: "Complete your registration to get started.",
    start: "Start registration",
    quickActions: "Quick actions",
    registerTitle: "Student registration",
    registerSubtitle: "Enter your information to register.",
    fullName: "Full name",
    fullNamePlaceholder: "Enter your full name",
    phone: "Phone number",
    phonePlaceholder: "Enter your phone number",
    address: "Current address",
    addressPlaceholder: "Enter your address",
    photo: "Profile photo",
    photoHint: "Add a photo (optional)",
    choosePhoto: "Choose photo",
    submit: "Submit registration",
    submitting: "Submitting...",
    profileTitle: "My profile",
    noProfile: "You haven't registered yet.",
    completeForm: "Complete the registration form to create your profile.",
    registrationDate: "Registration date",
    telegram: "Telegram account",
    saveNote: "Your information will be submitted for review.",
    success: "Registration form completed",
    successText: "This is a local preview. Your information has not been sent to the school yet.",
    backHome: "Back to home",
    required: "Please fill in your name, phone number, and address.",
    student: "Student",
    school: "Gete Sunday School",
    secure: "A place to learn, grow, and serve",
    menu: "Menu",
  },
  am: {
    welcome: "ወደ ጌጤ እንኳን በደህና መጡ",
    subtitle: "የእሁድ ትምህርት ቤት የተማሪ መግቢያ",
    home: "መነሻ",
    register: "ምዝገባ",
    profile: "የእኔ መገለጫ",
    language: "ቋንቋ",
    greeting: "ሰላም",
    overview: "የተማሪ መግቢያ",
    status: "የምዝገባ ሁኔታ",
    notRegistered: "አልተመዘገቡም",
    statusText: "ለመጀመር እባክዎ ይመዝገቡ።",
    start: "ምዝገባ ይጀምሩ",
    quickActions: "ፈጣን አማራጮች",
    registerTitle: "የተማሪ ምዝገባ",
    registerSubtitle: "ለመመዝገብ መረጃዎን ያስገቡ።",
    fullName: "ሙሉ ስም",
    fullNamePlaceholder: "ሙሉ ስምዎን ያስገቡ",
    phone: "ስልክ ቁጥር",
    phonePlaceholder: "ስልክ ቁጥርዎን ያስገቡ",
    address: "የመኖሪያ አድራሻ",
    addressPlaceholder: "አድራሻዎን ያስገቡ",
    photo: "የመገለጫ ፎቶ",
    photoHint: "ፎቶ ያክሉ (አማራጭ)",
    choosePhoto: "ፎቶ ይምረጡ",
    submit: "ምዝገባን ያስገቡ",
    submitting: "በመላክ ላይ...",
    profileTitle: "የእኔ መገለጫ",
    noProfile: "ገና አልተመዘገቡም።",
    completeForm: "መገለጫ ለመፍጠር የምዝገባ ቅጹን ይሙሉ።",
    registrationDate: "የምዝገባ ቀን",
    telegram: "የቴሌግራም መለያ",
    saveNote: "መረጃዎ ለግምገማ ይቀርባል።",
    success: "የምዝገባ ቅጹ ተሞልቷል",
    successText: "ይህ የአካባቢ ሙከራ ነው። መረጃዎ ገና ወደ ትምህርት ቤቱ አልተላከም።",
    backHome: "ወደ መነሻ",
    required: "እባክዎ ስም፣ ስልክ ቁጥር እና አድራሻ ይሙሉ።",
    student: "ተማሪ",
    school: "ጌጤ እሁድ ትምህርት ቤት",
    secure: "ለመማር፣ ለማደግ እና ለማገልገል ቦታ",
    menu: "ምናሌ",
  },
  ti: {
    welcome: "ናብ ጌጤ ብደሓን ምጹ",
    subtitle: "መእተዊ ተማሃሮ ቤት ትምህርቲ ሰንበት",
    home: "መበገሲ",
    register: "ምዝገባ",
    profile: "ፕሮፋይለይ",
    language: "ቋንቋ",
    greeting: "ሰላም",
    overview: "መእተዊ ተማሃራይ",
    status: "ኩነታት ምዝገባ",
    notRegistered: "ኣይተመዝገብካን",
    statusText: "ንምጅማር በጃኹም ተመዝገቡ።",
    start: "ምዝገባ ጀምር",
    quickActions: "ቅልጡፍ ኣማራጺታት",
    registerTitle: "ምዝገባ ተማሃራይ",
    registerSubtitle: "ንምምዝጋብ ሓበሬታኹም ኣእትዉ።",
    fullName: "ምሉእ ስም",
    fullNamePlaceholder: "ምሉእ ስምኩም ኣእትዉ",
    phone: "ቁጽሪ ተሌፎን",
    phonePlaceholder: "ቁጽሪ ተሌፎንኩም ኣእትዉ",
    address: "ኣድራሻ መንበሪ",
    addressPlaceholder: "ኣድራሻኹም ኣእትዉ",
    photo: "ፎቶ ፕሮፋይል",
    photoHint: "ፎቶ ወስኹ (ኣማራጺ)",
    choosePhoto: "ፎቶ ምረጽ",
    submit: "ምዝገባ ስደድ",
    submitting: "ይስደድ ኣሎ...",
    profileTitle: "ፕሮፋይለይ",
    noProfile: "ገና ኣይተመዝገብካን።",
    completeForm: "ፕሮፋይል ንምፍጣር ቅጥዒ ምዝገባ ምልኡ።",
    registrationDate: "ዕለት ምዝገባ",
    telegram: "መለለዪ ቴሌግራም",
    saveNote: "ሓበሬታኹም ንግምገማ ክቐርብ እዩ።",
    success: "ቅጥዒ ምዝገባ ተመሊኡ",
    successText: "እዚ ናይ ከባቢ ፈተነ እዩ። ሓበሬታኹም ገና ናብ ቤት ትምህርቲ ኣይተላእከን።",
    backHome: "ናብ መበገሲ",
    required: "በጃኹም ስም፣ ቁጽሪ ተሌፎንን ኣድራሻን ምልኡ።",
    student: "ተማሃራይ",
    school: "ጌጤ ቤት ትምህርቲ ሰንበት",
    secure: "ንምምሃር፣ ንምዕባይን ንምግልጋልን ቦታ",
    menu: "ምናሌ",
  },
};

type StudentForm = {
  name: string;
  phone: string;
  address: string;
};

function App() {
  const [telegramUser, setTelegramUser] =
    useState<TelegramUser | null>(null);

  const handleAuthenticated = useCallback((user: TelegramUser) => {
    setTelegramUser(user);
  }, []);

  const [page, setPage] = useState<Page>("home");
  const [language, setLanguage] = useState<Language>("en");
  const [showLanguages, setShowLanguages] = useState(false);
  const [form, setForm] = useState<StudentForm>({
    name: "",
    phone: "",
    address: "",
  });
  const [photo, setPhoto] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState("");

  const t = translations[language];

  const telegramName =
    [telegramUser?.first_name, telegramUser?.last_name]
      .filter(Boolean)
      .join(" ") ||
    WebApp.initDataUnsafe?.user?.first_name ||
    "Student";

  useEffect(() => {
    try {
      WebApp.ready();
      WebApp.expand();
    } catch {
      // The app can also be previewed in a normal browser.
    }
  }, []);

  function updateForm(field: keyof StudentForm, value: string) {
    setForm((previous) => ({ ...previous, [field]: value }));
  }

  function handlePhoto(file?: File) {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setError("Please select an image file.");
      return;
    }
    setPhoto(URL.createObjectURL(file));
    setError("");
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!form.name.trim() || !form.phone.trim() || !form.address.trim()) {
      setError(t.required);
      return;
    }

    setError("");
    setSubmitted(true);
  }

  function resetRegistration() {
    setSubmitted(false);
    setForm({ name: "", phone: "", address: "" });
    setPhoto(null);
    setPage("home");
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark"><GraduationCap size={25} /></div>
          <div>
            <div className="brand-name">GETE</div>
            <div className="brand-caption">SUNDAY SCHOOL</div>
          </div>
        </div>

        <div className="top-actions">
          <button
            className="language-button"
            onClick={() => setShowLanguages(!showLanguages)}
            aria-label={t.language}
          >
            <Languages size={17} />
            <span>{language.toUpperCase()}</span>
          </button>
          {showLanguages && (
            <div className="language-menu">
              {(["en", "am", "ti"] as Language[]).map((lang) => (
                <button
                  key={lang}
                  className={language === lang ? "selected" : ""}
                  onClick={() => {
                    setLanguage(lang);
                    setShowLanguages(false);
                  }}
                >
                  {lang === "en" ? "English" : lang === "am" ? "አማርኛ" : "ትግርኛ"}
                </button>
              ))}
            </div>
          )}
        </div>
      </header>

      <main className="main-content">
        <TelegramAccount onAuthenticated={handleAuthenticated} />
        {page === "home" && (
          <>
            <section className="welcome-card">
              <div className="welcome-pattern" />
              <div className="welcome-content">
                <span className="welcome-label">{t.school}</span>
                <h1>{t.welcome}</h1>
                <p>{t.subtitle}</p>
                <div className="welcome-bottom">
                  <span>{t.secure}</span>
                  <div className="welcome-icon"><GraduationCap size={30} /></div>
                </div>
              </div>
            </section>

            <section className="hello-row">
              <div>
                <p className="eyebrow">{t.greeting},</p>
                <h2>{telegramName} 👋</h2>
                <p className="muted">{t.overview}</p>
              </div>
              <div className="avatar"><UserRound size={25} /></div>
            </section>

            <section className="status-card">
              <div className="section-heading">
                <div className="status-icon"><Clock3 size={19} /></div>
                <span>{t.status}</span>
              </div>
              <div className="status-content">
                <span className="status-pill"><span className="status-dot" />{t.notRegistered}</span>
                <p>{t.statusText}</p>
              </div>
              <button className="primary-button" onClick={() => setPage("register")}>
                {t.start}<ArrowRight size={18} />
              </button>
            </section>

            <section className="quick-section">
              <h3>{t.quickActions}</h3>
              <button className="action-card" onClick={() => setPage("register")}>
                <div className="action-icon purple"><ClipboardList size={21} /></div>
                <div className="action-copy">
                  <strong>{t.register}</strong>
                  <span>{t.registerSubtitle}</span>
                </div>
                <ArrowRight size={19} className="action-arrow" />
              </button>
              <button className="action-card" onClick={() => setPage("profile")}>
                <div className="action-icon gold"><UserRound size={21} /></div>
                <div className="action-copy">
                  <strong>{t.profile}</strong>
                  <span>{t.completeForm}</span>
                </div>
                <ArrowRight size={19} className="action-arrow" />
              </button>
            </section>
          </>
        )}

        {page === "register" && (
          <section className="page-section">
            <button className="back-link" onClick={() => setPage("home")}>← {t.home}</button>
            {!submitted ? (
              <>
                <div className="page-heading">
                  <span className="heading-icon"><ClipboardList size={22} /></span>
                  <h1>{t.registerTitle}</h1>
                  <p>{t.registerSubtitle}</p>
                </div>

                <form className="form-card" onSubmit={handleSubmit}>
                  <label className="field-label">
                    {t.fullName}
                    <input
                      value={form.name}
                      onChange={(e) => updateForm("name", e.target.value)}
                      placeholder={t.fullNamePlaceholder}
                    />
                  </label>

                  <label className="field-label">
                    {t.phone}
                    <input
                      type="tel"
                      value={form.phone}
                      onChange={(e) => updateForm("phone", e.target.value)}
                      placeholder={t.phonePlaceholder}
                    />
                  </label>

                  <label className="field-label">
                    {t.address}
                    <input
                      value={form.address}
                      onChange={(e) => updateForm("address", e.target.value)}
                      placeholder={t.addressPlaceholder}
                    />
                  </label>

                  <div className="field-label">
                    {t.photo}
                    <p className="field-hint">{t.photoHint}</p>
                    <label className="photo-upload">
                      {photo ? (
                        <img src={photo} alt="Selected profile" className="photo-preview" />
                      ) : (
                        <span className="photo-placeholder"><Camera size={25} /></span>
                      )}
                      <span>{t.choosePhoto}</span>
                      <input
                        type="file"
                        accept="image/*"
                        capture="user"
                        onChange={(e) => handlePhoto(e.target.files?.[0])}
                        hidden
                      />
                    </label>
                  </div>

                  {error && <p className="error-message">{error}</p>}

                  <div className="notice">
                    <CheckCircle2 size={18} />
                    <span>{t.saveNote}</span>
                  </div>

                  <button className="primary-button submit-button" type="submit">
                    {t.submit}<ArrowRight size={18} />
                  </button>
                </form>
              </>
            ) : (
              <div className="success-card">
                <div className="success-icon"><CheckCircle2 size={38} /></div>
                <h2>{t.success}</h2>
                <p>{t.successText}</p>
                <button className="primary-button" onClick={resetRegistration}>
                  {t.backHome}<ArrowRight size={18} />
                </button>
              </div>
            )}
          </section>
        )}

        {page === "profile" && (
          <section className="page-section">
            <button className="back-link" onClick={() => setPage("home")}>← {t.home}</button>
            <div className="page-heading">
              <span className="heading-icon"><UserRound size={22} /></span>
              <h1>{t.profileTitle}</h1>
              <p>{t.overview}</p>
            </div>
            {submitted ? (
              <div className="profile-card">
                <div className="profile-avatar">
                  {photo ? <img src={photo} alt="Profile" /> : <UserRound size={34} />}
                </div>
                <h2>{form.name}</h2>
                <span className="status-pill"><span className="status-dot" />{t.notRegistered}</span>
                <div className="profile-detail"><Phone size={17} /><span>{form.phone}</span></div>
                <div className="profile-detail"><MapPin size={17} /><span>{form.address}</span></div>
                <p className="profile-note">{t.successText}</p>
              </div>
            ) : (
              <div className="empty-card">
                <div className="empty-icon"><UserRound size={32} /></div>
                <h2>{t.noProfile}</h2>
                <p>{t.completeForm}</p>
                <button className="primary-button" onClick={() => setPage("register")}>
                  {t.start}<ArrowRight size={18} />
                </button>
              </div>
            )}
          </section>
        )}
      </main>

      <nav className="bottom-nav">
        <button className={page === "home" ? "nav-item active" : "nav-item"} onClick={() => setPage("home")}>
          <Home size={21} /><span>{t.home}</span>
        </button>
        <button className={page === "register" ? "nav-item active" : "nav-item"} onClick={() => setPage("register")}>
          <ClipboardList size={21} /><span>{t.register}</span>
        </button>
        <button className={page === "profile" ? "nav-item active" : "nav-item"} onClick={() => setPage("profile")}>
          <UserRound size={21} /><span>{t.profile}</span>
        </button>
      </nav>
      <footer className="app-footer">GETE • SUNDAY SCHOOL MANAGEMENT</footer>
    </div>
  );
}

export default App;
