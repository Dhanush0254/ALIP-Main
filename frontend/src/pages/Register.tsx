import { Smile, User, UserPlus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import { Button } from "@/components/ui/Button";
import { FormField, Input, PasswordInput } from "@/components/ui/Field";
import { toast } from "@/components/ui/Toast";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { AuthShell } from "@/pages/AuthShell";

const USERNAME = /^[A-Za-z0-9_.-]{3,32}$/;

function passwordProblem(pw: string) {
  if (pw.length < 8) return "Use at least 8 characters.";
  if (!/[A-Za-z]/.test(pw) || !/\d/.test(pw)) return "Include at least one letter and one number.";
  return null;
}

export default function Register() {
  const { register, login } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [touched, setTouched] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const userErr = username && !USERNAME.test(username.trim()) ? "3–32 characters: letters, numbers, _ . -" : null;
  const pwErr = password ? passwordProblem(password) : null;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setTouched(true);
    if (!USERNAME.test(username.trim()) || passwordProblem(password)) return;
    setError(null);
    setBusy(true);
    try {
      await register(username.trim(), password, displayName.trim());
      await login(username.trim(), password);
      toast.success("Account created. Let's set up your semester.");
      // PublicOnly (App.tsx) sends a new user to /app/setup
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title="Create your account"
      subtitle="Next, you'll set up your semester, timetable and subjects."
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-violet-ink hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error && (
          <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}
        <FormField label="Your name" hint="Optional — shown on your dashboard">
          {(p) => <Input {...p} name="display_name" autoComplete="name" autoFocus maxLength={60} icon={<Smile />} value={displayName} onChange={(e) => setDisplayName(e.target.value)} />}
        </FormField>
        <FormField label="Username" error={touched || username.length > 2 ? userErr : null}>
          {(p) => (
            <Input {...p} name="username" autoComplete="username" required maxLength={32} icon={<User />} value={username} onChange={(e) => setUsername(e.target.value)} />
          )}
        </FormField>
        <FormField label="Password" hint="At least 8 characters, with a letter and a number" error={touched || password.length >= 8 ? pwErr : null}>
          {(p) => (
            <PasswordInput {...p} name="password" autoComplete="new-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          )}
        </FormField>
        <Button type="submit" className="w-full" loading={busy} disabled={!username.trim() || !password}>
          {!busy && <UserPlus />} Create account
        </Button>
      </form>
    </AuthShell>
  );
}
