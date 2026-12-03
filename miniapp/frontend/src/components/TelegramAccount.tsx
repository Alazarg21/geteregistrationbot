
import { useEffect, useState } from "react";
import WebApp from "@twa-dev/sdk";

export interface TelegramUser {
  id: string;
  first_name: string;
  last_name: string;
  username?: string | null;
  language_code?: string | null;
  is_admin: boolean;
}

interface AuthResponse {
  authenticated: boolean;
  user: TelegramUser;
}

interface TelegramAccountProps {
  onAuthenticated?: (user: TelegramUser) => void;
}

const API_URL =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export default function TelegramAccount({
  onAuthenticated,
}: TelegramAccountProps) {
  const [user, setUser] = useState<TelegramUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function authenticate() {
      try {
        WebApp.ready();
        WebApp.expand();

        // Use Telegram's signed initData, not initDataUnsafe.
        const initData = WebApp.initData;

        if (!initData) {
          throw new Error(
            "Open this application through the Gete Telegram bot to sign in."
          );
        }

        const response = await fetch(`${API_URL}/api/auth/telegram`, {
          method: "POST",
          headers: {
            "X-Telegram-Init-Data": initData,
          },
        });

        const result = await response.json();

        if (!response.ok) {
          throw new Error(
            result.detail || "Telegram authentication failed."
          );
        }

        const data = result as AuthResponse;

        if (!data.authenticated || !data.user) {
          throw new Error("Invalid authentication response.");
        }

        if (!cancelled) {
          setUser(data.user);
          setError("");

          // Give the verified Telegram user to the parent App.
          onAuthenticated?.(data.user);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to authenticate with Telegram."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    authenticate();

    return () => {
      cancelled = true;
    };
  }, [onAuthenticated]);

  if (loading) {
    return (
      <div className="telegram-account">
        <p>Connecting to Telegram...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="telegram-account telegram-account-error">
        <strong>Telegram sign-in required</strong>
        <p>{error}</p>
      </div>
    );
  }

  if (!user) return null;

  const fullName = [user.first_name, user.last_name]
    .filter(Boolean)
    .join(" ");

  return (
    <div className="telegram-account">
      <div className="telegram-account-info">
        <div className="telegram-account-avatar">
          {user.first_name?.charAt(0)?.toUpperCase() || "G"}
        </div>

        <div>
          <strong>{fullName}</strong>
          <p>
            {user.username ? `@${user.username}` : `ID: ${user.id}`}
          </p>
        </div>
      </div>

      {user.is_admin && (
        <span className="telegram-admin-label">
          Administrator
        </span>
      )}

      <span className="telegram-authenticated">
        Telegram verified
      </span>
    </div>
  );
}
