import { useState } from "react";
import { Loader2 } from "lucide-react";

import { supabase } from "./supabaseClient";

function Auth() {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [status, setStatus] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  async function handleEmailAuth(event) {
    event.preventDefault();

    setIsLoading(true);
    setStatus("");

    const authRequest =
      mode === "login"
        ? supabase.auth.signInWithPassword({
            email,
            password,
          })
        : supabase.auth.signUp({
            email,
            password,
            options: {
              emailRedirectTo: window.location.origin,
            },
          });

    const { error } = await authRequest;

    if (error) {
      setStatus(error.message);
    } else if (mode === "signup") {
      setStatus("Account created. Check your email to confirm your signup.");
    } else {
      setStatus("Signed in successfully.");
    }

    setIsLoading(false);
  }

  async function handleGoogleSignIn() {
    setIsLoading(true);
    setStatus("");

    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: window.location.origin,
      },
    });

    if (error) {
      setStatus(error.message);
      setIsLoading(false);
    }
  }

  return (
    <main className="auth-screen">
      <form className="auth-card" onSubmit={handleEmailAuth}>
        <p className="eyebrow">PDF RAG</p>
        <h1>{mode === "login" ? "Sign in" : "Create account"}</h1>

        <button className="google-button" type="button" onClick={handleGoogleSignIn} disabled={isLoading}>
          Continue with Google
        </button>

        <div className="auth-divider">or</div>

        <label>
          Email
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@example.com"
            required
          />
        </label>

        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Your password"
            minLength={6}
            required
          />
        </label>

        <button className="primary-button" type="submit" disabled={isLoading}>
          {isLoading && <Loader2 className="spin" size={18} />}
          {mode === "login" ? "Sign in" : "Sign up"}
        </button>

        <button
          className="link-button"
          type="button"
          onClick={() => {
            setMode(mode === "login" ? "signup" : "login");
            setStatus("");
          }}
        >
          {mode === "login" ? "Need an account? Sign up" : "Already have an account? Sign in"}
        </button>

        {status && <p className="status">{status}</p>}
      </form>
    </main>
  );
}

export default Auth;
