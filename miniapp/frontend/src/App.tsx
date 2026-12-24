
import { useCallback, useEffect, useState, type FormEvent } from "react";
import TelegramAccount, {
  type TelegramUser,
} from "./components/TelegramAccount";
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

const STUDENT_CLASSES = [
  "1ይ ዓመት",
  "2ይ ዓመት",
  "3ይ ዓመት",
  "4ይ ዓመት",
  "ነባር ኣባል",
];

const API_URL = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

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
    registered: "Registered",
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
    photoHint: "Add a photo (optional, maximum 5 MB)",
    choosePhoto: "Choose photo",
    submit: "Submit registration",
    submitting: "Submitting...",
    profileTitle: "My profile",
    noProfile: "You haven't registered yet.",
    completeForm: "Complete the registration form to create your profile.",
    registrationDate: "Registration date",
    telegram: "Telegram account",
    saveNote: "Your information will be submitted for registration.",
    success: "Registration successful!",
    successText: "Your information has been saved successfully.",
    studentId: "Your student ID",
    backHome: "Back to home",
    required: "Please complete all required fields.",
    telegramRequired: "Please open this application through the Gete Telegram bot.",
    photoInvalid: "Please select a JPG, PNG, or WEBP image smaller than 5 MB.",
    networkError: "Unable to connect to the registration server. Please try again.",
    student: "Student",
    school: "Gete Sunday School",
    secure: "A place to learn, grow, and serve",
    menu: "Menu",
    serviceStartDate: "Service start date",
    serviceDepartment: "Service department (optional)",
    selectDepartments: "Select all departments that apply",
    dateOfBirth: "Date of birth",
    ageGroup: "Age group",
    studentClass: "Class (ዓመት)",
    selectStudentClass: "Select your class",
    adults: "ዓበይቲ",
    youth: "ማእከለዎት",
    age: "Age",
    notProvided: "Not provided",
  },
  am: {
    welcome: "ወደ ጌቴ እንኳን በደህና መጡ",
    subtitle: "የእሁድ ትምህርት ቤት የተማሪ መግቢያ",
    home: "መነሻ",
    register: "ምዝገባ",
    profile: "የእኔ መገለጫ",
    language: "ቋንቋ",
    greeting: "ሰላም",
    overview: "የተማሪ መግቢያ",
    status: "የምዝገባ ሁኔታ",
    notRegistered: "አልተመዘገቡም",
    registered: "ተመዝግበዋል",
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
    photoHint: "ፎቶ ያክሉ (አማራጭ፣ ከ5 MB ያነሰ)",
    choosePhoto: "ፎቶ ይምረጡ",
    submit: "ምዝገባን ያስገቡ",
    submitting: "በመላክ ላይ...",
    profileTitle: "የእኔ መገለጫ",
    noProfile: "ገና አልተመዘገቡም።",
    completeForm: "መገለጫ ለመፍጠር የምዝገባ ቅጹን ይሙሉ።",
    registrationDate: "የምዝገባ ቀን",
    telegram: "የቴሌግራም መለያ",
    saveNote: "መረጃዎ ለምዝገባ ይላካል።",
    success: "ምዝገባው ተሳክቷል!",
    successText: "መረጃዎ በተሳካ ሁኔታ ተቀምጧል።",
    studentId: "የተማሪ መለያ ቁጥር",
    backHome: "ወደ መነሻ",
    required: "እባክዎ ሁሉንም አስፈላጊ መረጃዎች ይሙሉ።",
    telegramRequired: "እባክዎ ይህን መተግበሪያ በጌቴ ቴሌግራም ቦት በኩል ይክፈቱ።",
    photoInvalid: "እባክዎ JPG፣ PNG ወይም WEBP ፎቶ ከ5 MB ያነሰ ይምረጡ።",
    networkError: "ከምዝገባ ሰርቨር ጋር መገናኘት አልተቻለም። እንደገና ይሞክሩ።",
    student: "ተማሪ",
    school: "ጌቴ እሁድ ትምህርት ቤት",
    secure: "ለመማር፣ ለማደግ እና ለማገልገል ቦታ",
    menu: "ምናሌ",
    serviceStartDate: "የአገልግሎት መጀመሪያ ቀን",
    serviceDepartment: "የአገልግሎት ክፍል (አማራጭ)",
    selectDepartments: "የሚያገለግሉባቸውን ክፍሎች ይምረጡ",
    dateOfBirth: "የትውልድ ቀን",
    ageGroup: "የዕድሜ ቡድን",
    studentClass: "ክፍል (ዓመት)",
    selectStudentClass: "ክፍልዎን ይምረጡ",
    adults: "ዓበይቲ",
    youth: "ማእከለዎት",
    age: "ዕድሜ",
    notProvided: "አልተገለጸም",
  },
  ti: {
    welcome: "ናብ ጌቴ ብደሓን ምጹ",
    subtitle: "መእተዊ ተማሃሮ ቤት ትምህርቲ ሰንበት",
    home: "መበገሲ",
    register: "ምዝገባ",
    profile: "ፕሮፋይለይ",
    language: "ቋንቋ",
    greeting: "ሰላም",
    overview: "መእተዊ ተማሃራይ",
    status: "ኩነታት ምዝገባ",
    notRegistered: "ኣይተመዝገብካን",
    registered: "ተመዝጊብካ",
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
    photoHint: "ፎቶ ወስኹ (ኣማራጺ፣ ካብ 5 MB ዝነኣሰ)",
    choosePhoto: "ፎቶ ምረጽ",
    submit: "ምዝገባ ስደድ",
    submitting: "ይስደድ ኣሎ...",
    profileTitle: "ፕሮፋይለይ",
    noProfile: "ገና ኣይተመዝገብካን።",
    completeForm: "ፕሮፋይል ንምፍጣር ቅጥዒ ምዝገባ ምልኡ።",
    registrationDate: "ዕለት ምዝገባ",
    telegram: "መለለዪ ቴሌግራም",
    saveNote: "ሓበሬታኹም ንምዝገባ ክስደድ እዩ።",
    success: "ምዝገባ ብዓወት ተፈጺሙ!",
    successText: "ሓበሬታኹም ብዓወት ተቐሚጡ ኣሎ።",
    studentId: "መለለዪ ተማሃራይ",
    backHome: "ናብ መበገሲ",
    required: "በጃኹም ኩሉ ኣድላዪ ሓበሬታ ምልኡ።",
    telegramRequired: "በጃኹም እዚ መተግበሪ ብጌቴ ቴሌግራም ቦት ክፈትዎ።",
    photoInvalid: "በጃኹም JPG፣ PNG ወይ WEBP ፎቶ ካብ 5 MB ዝነኣሰ ምረጹ።",
    networkError: "ምስ ሰርቨር ምዝገባ ምትእስሳር ኣይተኻእለን። እንደገና ፈትኑ።",
    student: "ተማሃራይ",
    school: "ጌቴ ቤት ትምህርቲ ሰንበት",
    secure: "ንምምሃር፣ ንምዕባይን ንምግልጋልን ቦታ",
    menu: "ምናሌ",
    serviceStartDate: "መዓዝ ጀሚሩ",
    serviceDepartment: "ኣገልግሎት ክፍሊ (ኣማራጺ)",
    selectDepartments: "ዝምልከቱኹም ክፍልታት ምረጹ",
    dateOfBirth: "ዝተወለደሉ ዕለት",
    ageGroup: "ዓበይቲ ወይስ ማእከለዎት",
    studentClass: "ዓመት",
    selectStudentClass: "ዓመት ምረጹ",
    adults: "ዓበይቲ",
    youth: "ማእከለዎት",
    age: "ዕድመ",
    notProvided: "ኣይተገለጸን",
  },
};

type StudentForm = {
  name: string;
  phone: string;
  address: string;
  serviceDepartment: string[];
  serviceStartDate: string;
  dateOfBirth: string;
  ageGroup: string;
  studentClass: string;
};

type RegistrationResponse = {
  success?: boolean;
  message?: string;
  detail?: string;
  student?: {
    id: number;
    formatted_student_id?: string | null;
    name: string;
    phone: string;
    address: string;
    language: Language;
    registration_date?: string | null;
    service_start_date: string;
    service_department: string[];
    date_of_birth_ec?: string | null;
    date_of_birth: string;
    age_group: string;
    student_class: string;
    age: number;
  };
};

type StudentProfile = {
  id: number;
  formatted_student_id?: string | null;
  name: string;
  phone: string;
  address: string;
  language: Language;
  date?: string | null;
  registration_date?: string | null;
  photo_url?: string | null;
  service_start_date?: string | null;
  service_department?: string[] | null;
  date_of_birth?: string | null;
  date_of_birth_ec?: string | null;
  age_group?: string | null;
  student_class?: string | null;
  age?: number | null;
};

type ProfileStudent = Omit<StudentProfile, "service_department"> & {
  service_department?: string[] | string | null;
};

type ProfileResponse = {
  registered: boolean;
  student: ProfileStudent | null;
  detail?: string;
};

type PhotoUpdateResponse = {
  success?: boolean;
  message?: string;
  detail?: string;
  photo_url?: string | null;
};

function App() {
  const [telegramUser, setTelegramUser] =
    useState<TelegramUser | null>(null);

  const handleAuthenticated = useCallback((user: TelegramUser) => {
    setTelegramUser(user);
  }, []);

  const [page, setPage] = useState<Page>("home");
  const [language, setLanguage] = useState<Language>("ti");
  const [showLanguages, setShowLanguages] = useState(false);

  const [form, setForm] = useState<StudentForm>({
    name: "",
    phone: "",
    address: "",
    serviceDepartment: [],
    serviceStartDate: "",
    dateOfBirth: "",
    ageGroup: "",
    studentClass: "",
  });

  const [photo, setPhoto] = useState<string | null>(null);
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [submitted, setSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [registeredStudentId, setRegisteredStudentId] =
    useState<string | null>(null);
  const [error, setError] = useState("");

  const [studentProfile, setStudentProfile] =
    useState<StudentProfile | null>(null);

  const [profileLoading, setProfileLoading] = useState(false);
  const [profileLoadError, setProfileLoadError] = useState("");

  const [profilePhotoUrl, setProfilePhotoUrl] =
    useState<string | null>(null);

  const [photoUploading, setPhotoUploading] = useState(false);

  const t = translations[language];

  const telegramName =
    [telegramUser?.first_name, telegramUser?.last_name]
      .filter(Boolean)
      .join(" ") ||
    "Student";


  // Release old preview URLs when the selected photo changes.
  useEffect(() => {
    return () => {
      if (photo) URL.revokeObjectURL(photo);
    };
  }, [photo]);

  // Load the existing student profile after Telegram authentication.
  useEffect(() => {
    if (!telegramUser) {
      return;
    }

    let cancelled = false;

    async function loadStudentProfile() {
      const initData = window.Telegram?.WebApp?.initData;

      if (!initData) {
        setProfileLoadError(
          "Please open this application through the Gete Telegram bot."
        );
        return;
      }

      setProfileLoading(true);
      setProfileLoadError("");

      try {
        const response = await fetch(
          `${API_URL}/api/students/me`,
          {
            method: "GET",
            headers: {
              "X-Telegram-Init-Data": initData,
            },
          }
        );

        const result = (await response.json()) as ProfileResponse;

        if (!response.ok) {
          throw new Error(
            result.detail || "Could not load your student profile."
          );
        }

        if (cancelled) return;

        if (result.registered && result.student) {
          const student = result.student;
          const serviceDepartment = Array.isArray(
            student.service_department
          )
            ? student.service_department
            : student.service_department
              ? [student.service_department]
              : [];

          setStudentProfile({
            ...student,
            service_department: serviceDepartment,
          });

          setForm({
            name: student.name || "",
            phone: student.phone || "",
            address: student.address || "",
            serviceDepartment,
            serviceStartDate: student.service_start_date || "",
            dateOfBirth: student.date_of_birth_ec || student.date_of_birth || "",
            ageGroup: student.age_group || "",
            studentClass: student.student_class || "",
          });

          setRegisteredStudentId(
            student.formatted_student_id || String(student.id)
          );
          setLanguage(
            ["en", "am", "ti"].includes(student.language)
              ? student.language
              : "en"
          );

          setProfilePhotoUrl(student.photo_url || null);

          // Use the saved server photo, not an old temporary preview.
          setPhoto(null);
          setPhotoFile(null);

          setSubmitted(true);
        } else {
          setStudentProfile(null);
          setRegisteredStudentId(null);
          setProfilePhotoUrl(null);
          setSubmitted(false);
        }
      } catch (err) {
        if (!cancelled) {
          setProfileLoadError(
            err instanceof Error
              ? err.message
              : "Could not load your student profile."
          );
        }
      } finally {
        if (!cancelled) {
          setProfileLoading(false);
        }
      }
    }

    void loadStudentProfile();

    return () => {
      cancelled = true;
    };
  }, [telegramUser]);

  function updateForm<K extends keyof StudentForm>(
    field: K,
    value: StudentForm[K]
  ) {
    setForm((previous) => ({ ...previous, [field]: value }));
  }

  function toggleDepartment(department: string) {
    setForm((previous) => ({
      ...previous,
      serviceDepartment: previous.serviceDepartment.includes(department)
        ? previous.serviceDepartment.filter(
            (item) => item !== department
          )
        : [...previous.serviceDepartment, department],
    }));
  }

  function handlePhoto(file?: File) {
    if (!file) return;

    const allowedTypes = [
      "image/jpeg",
      "image/png",
      "image/webp",
    ];

    if (
      !allowedTypes.includes(file.type) ||
      file.size > 5 * 1024 * 1024
    ) {
      setError(t.photoInvalid);
      return;
    }

    setPhoto(URL.createObjectURL(file));
    setPhotoFile(file);
    setError("");
  }

  async function handleProfilePhoto(file?: File) {
    if (!file) return;

    const allowedTypes = [
      "image/jpeg",
      "image/png",
      "image/webp",
    ];

    if (
      !allowedTypes.includes(file.type) ||
      file.size > 5 * 1024 * 1024
    ) {
      setError(t.photoInvalid);
      return;
    }

    const initData = window.Telegram?.WebApp?.initData;

    if (!telegramUser || !initData) {
      setError(t.telegramRequired);
      return;
    }

    setPhotoUploading(true);
    setError("");

    try {
      const photoData = new FormData();
      photoData.append("photo", file);

      const response = await fetch(
        `${API_URL}/api/students/photo`,
        {
          method: "POST",
          headers: {
            "X-Telegram-Init-Data": initData,
          },
          body: photoData,
        }
      );

      const result =
        (await response.json()) as PhotoUpdateResponse;

      if (!response.ok || !result.success) {
        throw new Error(
          result.detail ||
          result.message ||
          "Could not update your profile photo."
        );
      }

      setProfilePhotoUrl(result.photo_url || null);
      setPhoto(null);
      setPhotoFile(null);

      setStudentProfile((previous) =>
        previous
          ? {
              ...previous,
              photo_url: result.photo_url || null,
            }
          : previous
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not update your profile photo."
      );
    } finally {
      setPhotoUploading(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (
      !form.name.trim() ||
      !form.phone.trim() ||
      !form.address.trim() ||
      !form.serviceStartDate ||
      !form.dateOfBirth ||
      !form.ageGroup ||
      !form.studentClass
    ) {
      setError(t.required);
      return;
    }

    const initData = window.Telegram?.WebApp?.initData;

    if (!telegramUser || !initData) {
      setError(t.telegramRequired);
      return;
    }

    setSubmitting(true);
    setError("");

    try {
      const registrationData = new FormData();

      registrationData.append("name", form.name.trim());
      registrationData.append("phone", form.phone.trim());
      registrationData.append("address", form.address.trim());
      registrationData.append(
        "service_start_date",
        form.serviceStartDate
      );
      registrationData.append("date_of_birth", form.dateOfBirth);
      registrationData.append("age_group", form.ageGroup);
      registrationData.append("student_class", form.studentClass);
      form.serviceDepartment.forEach((department) => {
        registrationData.append("service_department", department);
      });
      registrationData.append("language", language);

      if (photoFile) {
        registrationData.append("photo", photoFile);
      }

      const response = await fetch(
        `${API_URL}/api/students/register`,
        {
          method: "POST",
          headers: {
            "X-Telegram-Init-Data": initData,
          },
          body: registrationData,
        }
      );

      const result = (await response.json()) as RegistrationResponse;

      if (!response.ok) {
        throw new Error(
          result.detail ||
          result.message ||
          t.networkError
        );
      }

      if (!result.success || !result.student?.id) {
        throw new Error(t.networkError);
      }

      setRegisteredStudentId(
        result.student.formatted_student_id || String(result.student.id)
      );

      setStudentProfile({
        id: result.student.id,
        formatted_student_id: result.student.formatted_student_id,
        name: result.student.name,
        phone: result.student.phone,
        address: result.student.address,
        language: result.student.language,
        registration_date: result.student.registration_date,
        service_start_date: result.student.service_start_date,
        service_department: result.student.service_department,
        date_of_birth: result.student.date_of_birth,
        date_of_birth_ec: result.student.date_of_birth_ec,
        age_group: result.student.age_group,
        student_class: result.student.student_class,
        age: result.student.age,
      });

      setSubmitted(true);
      setError("");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : t.networkError
      );
    } finally {
      setSubmitting(false);
    }
  }

  function resetRegistration() {
    setError("");
    setPage("home");
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <GraduationCap size={25} />
          </div>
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
                  {lang === "en"
                    ? "English"
                    : lang === "am"
                      ? "አማርኛ"
                      : "ትግርኛ"}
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
                  <div className="welcome-icon">
                    <GraduationCap size={30} />
                  </div>
                </div>
              </div>
            </section>

            <section className="hello-row">
              <div>
                <p className="eyebrow">{t.greeting},</p>
                <h2>{telegramName} 👋</h2>
                <p className="muted">{t.overview}</p>
              </div>
              <div className="avatar">
                <UserRound size={25} />
              </div>
            </section>

            <section className="status-card">
              <div className="section-heading">
                <div className="status-icon">
                  <Clock3 size={19} />
                </div>
                <span>{t.status}</span>
              </div>

              <div className="status-content">
                <span className="status-pill">
                  <span className="status-dot" />
                  {profileLoading
                    ? "Checking..."
                    : profileLoadError
                      ? "Unable to check"
                      : submitted
                        ? t.registered
                        : t.notRegistered}
                </span>
                <p>
                  {profileLoading
                    ? "Checking your registration..."
                    : profileLoadError
                      ? profileLoadError
                      : submitted
                        ? `${t.studentId}: ${registeredStudentId}`
                        : t.statusText}
                </p>
              </div>

              {!submitted && !profileLoading && !profileLoadError && (
                <button
                  className="primary-button"
                  onClick={() => setPage("register")}
                >
                  {t.start}
                  <ArrowRight size={18} />
                </button>
              )}
            </section>

            <section className="quick-section">
              <h3>{t.quickActions}</h3>

              {!submitted && !profileLoading && !profileLoadError && (
                <button
                  className="action-card"
                  onClick={() => setPage("register")}
                >
                  <div className="action-icon purple">
                    <ClipboardList size={21} />
                  </div>
                  <div className="action-copy">
                    <strong>{t.register}</strong>
                    <span>{t.registerSubtitle}</span>
                  </div>
                  <ArrowRight size={19} className="action-arrow" />
                </button>
              )}

              <button
                className="action-card"
                onClick={() => setPage("profile")}
              >
                <div className="action-icon gold">
                  <UserRound size={21} />
                </div>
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
            <button
              className="back-link"
              onClick={() => setPage("home")}
            >
              ← {t.home}
            </button>

            {profileLoading ? (
              <div className="empty-card">
                <p>Checking your registration...</p>
              </div>
            ) : profileLoadError ? (
              <div className="empty-card">
                <p className="error-message">{profileLoadError}</p>
              </div>
            ) : !submitted ? (
              <>
                <div className="page-heading">
                  <span className="heading-icon">
                    <ClipboardList size={22} />
                  </span>
                  <h1>{t.registerTitle}</h1>
                  <p>{t.registerSubtitle}</p>
                </div>

                <form className="form-card" onSubmit={handleSubmit}>
                  <label className="field-label">
                    {t.fullName}
                    <input
                      value={form.name}
                      onChange={(e) =>
                        updateForm("name", e.target.value)
                      }
                      placeholder={t.fullNamePlaceholder}
                      maxLength={150}
                      required
                    />
                  </label>

                  <label className="field-label">
                    {t.phone}
                    <input
                      type="tel"
                      value={form.phone}
                      onChange={(e) =>
                        updateForm("phone", e.target.value)
                      }
                      placeholder={t.phonePlaceholder}
                      maxLength={40}
                      required
                    />
                  </label>

                  <label className="field-label">
                    {t.address}
                    <input
                      value={form.address}
                      onChange={(e) =>
                        updateForm("address", e.target.value)
                      }
                      placeholder={t.addressPlaceholder}
                      maxLength={250}
                      required
                    />
                  </label>

                  <div className="field-label department-field">
                    <span>{t.serviceDepartment}</span>
                    <p className="field-hint">
                      {t.selectDepartments}
                    </p>
                    <div className="department-options">
                      {[
                        "ትምህርቲ",
                        "መዝሙር",
                        "ልምዓት",
                        "ስነ ጽሑፍ",
                        "መርኃግብሪ",
                        "ርክብ",
                        "ንብረት",
                      ].map((department) => (
                        <label
                          key={department}
                          className="department-option"
                        >
                          <input
                            type="checkbox"
                            checked={form.serviceDepartment.includes(
                              department
                            )}
                            onChange={() =>
                              toggleDepartment(department)
                            }
                          />
                          <span>{department}</span>
                        </label>
                      ))}
                    </div>
                  </div>

                  <label className="field-label">
                    {t.serviceStartDate} (E.C.)
                    <input
                      type="text"
                      inputMode="numeric"
                      placeholder="DD/MM/YYYY (e.g. 15/03/2018)"
                      value={form.serviceStartDate}
                      maxLength={10}
                      pattern="[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}"
                      onChange={(e) =>
                        updateForm("serviceStartDate", e.target.value)
                      }
                      required
                    />
                  </label>

                  <label className="field-label">
                    {t.dateOfBirth} (E.C.)
                    <input
                      type="text"
                      inputMode="numeric"
                      placeholder="DD/MM/YYYY (e.g. 15/03/2018)"
                      value={form.dateOfBirth}
                      maxLength={10}
                      pattern="[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}"
                      onChange={(e) =>
                        updateForm("dateOfBirth", e.target.value)
                      }
                      required
                    />
                  </label>

                  <label className="field-label">
                    {t.ageGroup}
                    <select
                      value={form.ageGroup}
                      onChange={(e) =>
                        updateForm("ageGroup", e.target.value)
                      }
                      required
                    >
                      <option value="">{t.ageGroup}</option>
                      <option value="ዓበይቲ">{t.adults}</option>
                      <option value="ማእከለዎት">{t.youth}</option>
                    </select>
                  </label>

                  <label className="field-label">
                    {t.studentClass}
                    <select
                      value={form.studentClass}
                      onChange={(e) =>
                        updateForm("studentClass", e.target.value)
                      }
                      required
                    >
                      <option value="">{t.selectStudentClass}</option>

                      {STUDENT_CLASSES.map((studentClass) => (
                        <option key={studentClass} value={studentClass}>
                          {studentClass}
                        </option>
                      ))}
                    </select>
                  </label>

                  <div className="field-label">
                    {t.photo}
                    <p className="field-hint">{t.photoHint}</p>

                    <label className="photo-upload">
                      {photo ? (
                        <img
                          src={photo}
                          alt="Selected profile"
                          className="photo-preview"
                        />
                      ) : (
                        <span className="photo-placeholder">
                          <Camera size={25} />
                        </span>
                      )}

                      <span>{t.choosePhoto}</span>

                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        capture="user"
                        onChange={(e) =>
                          handlePhoto(e.target.files?.[0])
                        }
                        hidden
                      />
                    </label>
                  </div>

                  {error && (
                    <p className="error-message" role="alert">
                      {error}
                    </p>
                  )}

                  <div className="notice">
                    <CheckCircle2 size={18} />
                    <span>{t.saveNote}</span>
                  </div>

                  <button
                    className="primary-button submit-button"
                    type="submit"
                    disabled={submitting}
                  >
                    {submitting ? t.submitting : t.submit}
                    {!submitting && <ArrowRight size={18} />}
                  </button>
                </form>
              </>
            ) : (
              <div className="success-card">
                <div className="success-icon">
                  <CheckCircle2 size={38} />
                </div>
                <h2>{t.success}</h2>
                <p>{t.successText}</p>
                <p>
                  <strong>
                    {t.studentId}: {registeredStudentId}
                  </strong>
                </p>
                <button
                  className="primary-button"
                  onClick={() => setPage("profile")}
                >
                  {t.profile}
                  <ArrowRight size={18} />
                </button>
                <button
                  className="back-link"
                  onClick={resetRegistration}
                >
                  {t.backHome}
                </button>
              </div>
            )}
          </section>
        )}

        {page === "profile" && (
          <section className="page-section">
            <button
              className="back-link"
              onClick={() => setPage("home")}
            >
              ← {t.home}
            </button>

            <div className="page-heading">
              <span className="heading-icon">
                <UserRound size={22} />
              </span>
              <h1>{t.profileTitle}</h1>
              <p>{t.overview}</p>
            </div>

            {profileLoading ? (
              <div className="empty-card">
                <p>Loading your student profile...</p>
              </div>
            ) : profileLoadError ? (
              <div className="empty-card">
                <p className="error-message">{profileLoadError}</p>
              </div>
            ) : submitted ? (
              <div className="profile-card">
                <div className="profile-avatar">
                  {photo || profilePhotoUrl ? (
                    <img
                      src={photo || profilePhotoUrl || ""}
                      alt="Profile"
                    />
                  ) : (
                    <UserRound size={34} />
                  )}
                </div>

                <label className="photo-upload">
                  <Camera size={20} />
                  <span>
                    {photoUploading
                      ? "Uploading photo..."
                      : "Change profile photo"}
                  </span>

                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    capture="user"
                    disabled={photoUploading}
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      void handleProfilePhoto(file);
                      e.currentTarget.value = "";
                    }}
                    hidden
                  />
                </label>

                {error && (
                  <p className="error-message" role="alert">
                    {error}
                  </p>
                )}

                <h2>{studentProfile?.name || form.name}</h2>

                <span className="status-pill">
                  <span className="status-dot" />
                  {t.registered}
                </span>

                <div className="profile-detail">
                  <ClipboardList size={17} />
                  <span>
                    {t.studentId}: {registeredStudentId}
                  </span>
                </div>

                <div className="profile-detail">
                  <Phone size={17} />
                  <span>{studentProfile?.phone || form.phone}</span>
                </div>

                <div className="profile-detail">
                  <MapPin size={17} />
                  <span>{studentProfile?.address || form.address}</span>
                </div>

                <div className="profile-detail">
                  <span>
                    {t.registrationDate}:{" "}
                    {studentProfile?.registration_date || t.notProvided}
                  </span>
                </div>

                <div className="profile-detail">
                  <span>
                    {t.serviceStartDate}:{" "}
                    {studentProfile?.service_start_date || t.notProvided}
                  </span>
                </div>

                <div className="profile-detail">
                  <span>
                    {t.serviceDepartment}:{" "}
                    {studentProfile?.service_department?.length
                      ? studentProfile.service_department.join(", ")
                      : t.notProvided}
                  </span>
                </div>

                <div className="profile-detail">
                  <span>
                    {t.dateOfBirth}:{" "}
                    {studentProfile?.date_of_birth_ec ||
                      studentProfile?.date_of_birth ||
                      t.notProvided}
                  </span>
                </div>

                <div className="profile-detail">
                  <span>
                    {t.ageGroup}:{" "}
                    {studentProfile?.age_group || t.notProvided}
                  </span>
                </div>

                <div className="profile-detail">
                  <span>
                    {t.studentClass}:{" "}
                    {studentProfile?.student_class || t.notProvided}
                  </span>
                </div>

                <div className="profile-detail">
                  <span>
                    {t.age}:{" "}
                    {studentProfile?.age ?? t.notProvided}
                  </span>
                </div>

                <p className="profile-note">{t.successText}</p>
              </div>
            ) : (
              <div className="empty-card">
                <div className="empty-icon">
                  <UserRound size={32} />
                </div>
                <h2>{t.noProfile}</h2>
                <p>{t.completeForm}</p>
                <button
                  className="primary-button"
                  onClick={() => setPage("register")}
                >
                  {t.start}
                  <ArrowRight size={18} />
                </button>
              </div>
            )}
          </section>
        )}
      </main>

      <nav className="bottom-nav">
        <button
          className={page === "home" ? "nav-item active" : "nav-item"}
          onClick={() => setPage("home")}
        >
          <Home size={21} />
          <span>{t.home}</span>
        </button>

        <button
          className={page === "register" ? "nav-item active" : "nav-item"}
          onClick={() => setPage("register")}
        >
          <ClipboardList size={21} />
          <span>{t.register}</span>
        </button>

        <button
          className={page === "profile" ? "nav-item active" : "nav-item"}
          onClick={() => setPage("profile")}
        >
          <UserRound size={21} />
          <span>{t.profile}</span>
        </button>
      </nav>

      <footer className="app-footer">
        GETE • SUNDAY SCHOOL MANAGEMENT
      </footer>
    </div>
  );
}

export default App;
