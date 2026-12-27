"use client";

import { FormEvent, KeyboardEvent, useCallback, useEffect, useRef, useState } from "react";

type Diet = "veg" | "jain" | "eggetarian" | "nonveg";
type Profile = { diet: Diet; allergens: string[]; city: string; budget: number; address: string | null };
type CartItem = { dish_id: string; restaurant_id: string; name: string; quantity: number; unit_price: number; line_total: number };
type Cart = { items: CartItem[]; subtotal: number; budget: number; version: number };
type ToolCall = { name: string; arguments: Record<string, unknown>; result: unknown };
type PreviewItem = { dish_id: string; restaurant_id: string; name: string; quantity: number; unit_price: number; line_total: number };
type Preview = {
  items: PreviewItem[];
  subtotal: number;
  budget: number;
  max_total: number;
  requires_additional_confirmation: boolean;
};
type GenieResponse = {
  conversation_id: string;
  message: string;
  tool_calls: ToolCall[];
  cart: Cart;
  preview: Preview | null;
  order: { id: string; status: string; subtotal: number } | null;
  awaiting_confirmation: boolean;
  confirmation_step: "high_value_acknowledgement" | "place_order" | null;
  pending_confirmation_id: string | null;
};
type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  toolCalls?: ToolCall[];
  preview?: Preview | null;
  order?: GenieResponse["order"];
  streaming?: boolean;
};

const ALLERGEN_OPTIONS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"];
const TOKEN_KEY = "twiggy-genie-token";

async function apiRequest<T>(path: string, token: string | null, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(path, { ...init, headers });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) message = body.detail;
    } catch {
      // Keep the status fallback when the proxy returns a non-JSON error.
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

function money(value: number): string {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(value);
}

function AuthPanel({ onAuthenticated }: { onAuthenticated: (token: string, profile: Profile) => void }) {
  const [mode, setMode] = useState<"login" | "signup">("signup");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [diet, setDiet] = useState<Diet>("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [city, setCity] = useState("");
  const [budget, setBudget] = useState("500");
  const [address, setAddress] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const path = mode === "signup" ? "/api/auth/signup" : "/api/auth/login";
      const payload = mode === "signup"
        ? { email, password, profile: { diet, allergens, city, budget: Number(budget), address } }
        : { email, password };
      const result = await apiRequest<{ token: string }>(path, null, { method: "POST", body: JSON.stringify(payload) });
      const profile = await apiRequest<Profile>("/api/profile", result.token);
      onAuthenticated(result.token, profile);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-shell">
      <section className="auth-card" aria-labelledby="auth-title">
        <div className="brand-lockup"><span className="brand-mark">t</span><span>Twiggy Genie</span></div>
        <p className="eyebrow">Your food, your call</p>
        <h1 id="auth-title">Order with a little help.</h1>
        <p className="muted auth-copy">Tell Genie what sounds good. Review the cart before anything is ordered.</p>
        <div className="auth-tabs" role="tablist" aria-label="Account access">
          <button type="button" role="tab" aria-selected={mode === "signup"} onClick={() => setMode("signup")}>Create account</button>
          <button type="button" role="tab" aria-selected={mode === "login"} onClick={() => setMode("login")}>Sign in</button>
        </div>
        <form className="auth-form" onSubmit={submit}>
          <label>Email<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
          <label>Password<input type="password" autoComplete={mode === "signup" ? "new-password" : "current-password"} value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
          {mode === "signup" && (
            <>
              <div className="form-row">
                <label>Diet<select value={diet} onChange={(event) => setDiet(event.target.value as Diet)}>
                  <option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option>
                </select></label>
                <label>City<input value={city} onChange={(event) => setCity(event.target.value)} maxLength={80} required /></label>
              </div>
              <label>Delivery address<input value={address} onChange={(event) => setAddress(event.target.value)} maxLength={500} required /></label>
              <label>Order budget in rupees<input type="number" min="1" value={budget} onChange={(event) => setBudget(event.target.value)} required /></label>
              <fieldset className="allergen-fieldset">
                <legend>Allergies</legend>
                <p className="field-hint">We filter using available dish tags. Preparation and cross-contamination can’t be guaranteed.</p>
                <div className="allergen-list">
                  {ALLERGEN_OPTIONS.map((allergen) => (
                    <label className="check-label" key={allergen}>
                      <input type="checkbox" checked={allergens.includes(allergen)} onChange={(event) => setAllergens((current) => event.target.checked ? [...current, allergen] : current.filter((item) => item !== allergen))} />
                      {allergen.replace("_", " ")}
                    </label>
                  ))}
                </div>
              </fieldset>
            </>
          )}
          {error && <p className="error-banner" role="alert">{error}</p>}
          <button className="primary-button auth-submit" type="submit" disabled={busy}>{busy ? "Working…" : mode === "signup" ? "Create account" : "Sign in"}</button>
        </form>
      </section>
    </main>
  );
}

export default function Home() {
  const [token, setToken] = useState<string | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [pendingConfirmationId, setPendingConfirmationId] = useState<string | null>(null);
  const [confirmationStep, setConfirmationStep] = useState<GenieResponse["confirmation_step"]>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [cartError, setCartError] = useState("");
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const refreshCart = useCallback(async (activeToken: string) => {
    try {
      const current = await apiRequest<Cart>("/api/cart", activeToken);
      setCart(current);
      setCartError("");
    } catch (caught) {
      setCartError(caught instanceof Error ? caught.message : "Cart is unavailable.");
    }
  }, []);

  useEffect(() => {
    const stored = window.sessionStorage.getItem(TOKEN_KEY);
    if (!stored) {
      setAuthReady(true);
      return;
    }
    setToken(stored);
    void apiRequest<Profile>("/api/profile", stored).then((currentProfile) => {
      setProfile(currentProfile);
      void refreshCart(stored);
    }).catch(() => {
      window.sessionStorage.removeItem(TOKEN_KEY);
      setToken(null);
    }).finally(() => setAuthReady(true));
  }, [refreshCart]);

  useEffect(() => {
    if (!token) return;
    const timer = window.setInterval(() => void refreshCart(token), 12000);
    return () => window.clearInterval(timer);
  }, [token, refreshCart]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  function authenticated(nextToken: string, nextProfile: Profile) {
    window.sessionStorage.setItem(TOKEN_KEY, nextToken);
    setToken(nextToken);
    setProfile(nextProfile);
    setAuthReady(true);
    setError("");
    void refreshCart(nextToken);
  }

  function signOut() {
    window.sessionStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setProfile(null);
    setMessages([]);
    setConversationId(null);
    setPendingConfirmationId(null);
    setConfirmationStep(null);
    setCart(null);
    setError("");
  }

  async function sendMessage(text: string, confirmationId?: string) {
    const activeToken = token;
    const trimmed = text.trim();
    if (!activeToken || !trimmed || busy) return;
    const likelyAffirmative = /^(yes|yeah|yep|sure|okay|ok|confirm|confirmed|go ahead|proceed|place it|place the order|place this order|i confirm|do it|please do|let's do it)[.! ]*$/i.test(trimmed);
    if (!confirmationId && pendingConfirmationId && !likelyAffirmative) {
      setPendingConfirmationId(null);
      setConfirmationStep(null);
    }
    const nextMessages: ChatMessage[] = [...messages, { role: "user", content: trimmed }];
    setMessages([...nextMessages, { role: "assistant", content: "", streaming: true }]);
    setDraft("");
    setBusy(true);
    setError("");
    try {
      const payload: {
        conversation_id?: string;
        messages: { role: "user" | "assistant"; content: string }[];
        confirmation_id?: string;
      } = {
        ...(conversationId ? { conversation_id: conversationId } : {}),
        messages: nextMessages.slice(-20).map(({ role, content }) => ({ role, content })),
      };
      if (confirmationId) payload.confirmation_id = confirmationId;
      const response = await fetch("/api/genie/chat/stream", {
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${activeToken}` },
        method: "POST",
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        let message = `Request failed (${response.status})`;
        try {
          const body = (await response.json()) as { detail?: string };
          if (body.detail) message = body.detail;
        } catch {
          // Keep the status fallback.
        }
        throw new Error(message);
      }
      if (!response.body) throw new Error("The response stream was unavailable.");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      const completion: { result?: GenieResponse } = {};
      let streamError: string | null = null;

      function handleEvent(block: string) {
        let eventName = "message";
        const dataLines: string[] = [];
        for (const line of block.split("\n")) {
          if (line.startsWith("event:")) eventName = line.slice(6).trim();
          if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
        }
        if (dataLines.length === 0) return;
        const data = JSON.parse(dataLines.join("\n")) as Record<string, unknown>;
        if (eventName === "error") {
          streamError = typeof data.detail === "string" ? data.detail : "Genie could not complete the request.";
        } else if (eventName === "text_delta" && typeof data.text === "string") {
          setMessages((current) => current.map((message, index) => index === current.length - 1 && message.streaming
            ? { ...message, content: message.content + data.text }
            : message));
        } else if (eventName === "tool_call") {
          const call = data as unknown as ToolCall;
          setMessages((current) => current.map((message, index) => index === current.length - 1 && message.streaming
            ? { ...message, toolCalls: [...(message.toolCalls ?? []), call] }
            : message));
        } else if (eventName === "complete") {
          completion.result = data as unknown as GenieResponse;
        }
      }

      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value, { stream: !done });
        let boundary = buffer.indexOf("\n\n");
        while (boundary >= 0) {
          handleEvent(buffer.slice(0, boundary));
          buffer = buffer.slice(boundary + 2);
          boundary = buffer.indexOf("\n\n");
        }
        if (done) break;
      }
      if (streamError) throw new Error(streamError);
      const result = completion.result;
      if (!result) throw new Error("Genie ended the response before completing the turn.");
      setConversationId(result.conversation_id);
      setPendingConfirmationId(result.pending_confirmation_id);
      setConfirmationStep(result.confirmation_step);
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: result.message,
          toolCalls: result.tool_calls,
          preview: result.preview,
          order: result.order,
          streaming: false,
        },
      ]);
      setCart(result.cart);
      void refreshCart(activeToken);
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : "Genie couldn’t complete that request.";
      setError(message);
      setMessages((current) => current.map((entry, index) => index === current.length - 1 && entry.streaming
        ? { ...entry, content: entry.content || "Genie couldn’t complete that request.", streaming: false }
        : entry));
      if (caught instanceof Error && /invalid or missing bearer|invalid bearer/i.test(caught.message)) signOut();
    } finally {
      setBusy(false);
    }
  }

  function onComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendMessage(draft);
    }
  }

  if (!authReady) return <main className="auth-shell"><div className="loading-mark">t</div></main>;
  if (!token || !profile) return <AuthPanel onAuthenticated={authenticated} />;

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand-lockup"><span className="brand-mark">t</span><span>Twiggy Genie</span></div>
        <div className="account-strip">
          <span className="profile-chip"><span className="status-dot" />{profile.city} · {profile.diet}</span>
          <button className="quiet-button" type="button" onClick={signOut}>Sign out</button>
        </div>
      </header>

      <div className="workspace">
        <section className="chat-panel" aria-label="Genie chat">
          <div className="chat-heading">
            <div><p className="eyebrow">Your food assistant</p><h1>What sounds good?</h1></div>
            <span className="online-label"><span className="status-dot" />Ready</span>
          </div>
          <div className="conversation" aria-live="polite">
            {messages.length === 0 && (
              <div className="welcome-card">
                <div className="welcome-icon">✳</div>
                <h2>Let’s find your next meal.</h2>
                <p className="muted">I’ll check your food preferences, build a cart, and show you the full preview before ordering.</p>
                <div className="suggestions">
                  {["Find a vegetarian restaurant in my city", "Show my cart", "I’m looking for something spicy"].map((suggestion) => (
                    <button key={suggestion} type="button" onClick={() => void sendMessage(suggestion)}>{suggestion}<span aria-hidden="true">↗</span></button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((message, index) => (
              <article className={`message-row ${message.role}`} key={`${message.role}-${index}`}>
                {message.role === "assistant" && <div className="assistant-avatar" aria-hidden="true">t</div>}
                <div className="message-stack">
                  <div className="message-bubble"><p>{message.content}</p></div>
                  {message.preview && <PreviewCard preview={message.preview} />}
                  {message.order && <div className="order-status"><span>Order submitted</span><strong>{message.order.status.replaceAll("_", " ")}</strong><small>{money(message.order.subtotal)} · #{message.order.id.slice(0, 8)}</small></div>}
                  {!!message.toolCalls?.length && <ToolTrace calls={message.toolCalls} />}
                </div>
                {message.role === "user" && <div className="user-avatar" aria-hidden="true">{profile.city.slice(0, 1).toUpperCase()}</div>}
              </article>
            ))}
            {busy && <div className="thinking-row"><div className="assistant-avatar">t</div><div className="thinking-bubble"><span /><span /><span /> <small>Genie is checking</small></div></div>}
            <div ref={chatEndRef} />
          </div>
          {pendingConfirmationId && confirmationStep && !busy && (
            <div className="confirmation-card sticky-confirmation">
              <div className="confirmation-check">✓</div>
              <div><strong>{confirmationStep === "high_value_acknowledgement" ? "Confirm this high-value preview" : "Ready to place your order?"}</strong><p>{confirmationStep === "high_value_acknowledgement" ? "Your order is above ₹2,000. This is the first of two confirmations." : "This confirmation applies to the exact cart shown above."}</p></div>
              <button className="primary-button" type="button" onClick={() => void sendMessage(confirmationStep === "high_value_acknowledgement" ? "Yes, confirm the high-value order." : "Yes, place the order.", pendingConfirmationId)}>
                {confirmationStep === "high_value_acknowledgement" ? "Confirm preview" : "Place order"}
              </button>
            </div>
          )}
          {error && <div className="error-banner chat-error" role="alert"><span>{error}</span><button type="button" aria-label="Dismiss error" onClick={() => setError("")}>×</button></div>}
          <form className="composer" onSubmit={(event) => { event.preventDefault(); void sendMessage(draft); }}>
            <textarea value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={onComposerKeyDown} placeholder="Ask Genie to find a dish or update your cart…" rows={1} aria-label="Message Genie" disabled={busy} />
            <button className="send-button" type="submit" aria-label="Send message" disabled={busy || !draft.trim()}>↑</button>
            <p>Review your cart and confirm before an order is placed.</p>
          </form>
        </section>

        <aside className="cart-panel" aria-label="Your cart">
          <div className="cart-heading"><div><p className="eyebrow">Your order</p><h2>Cart <span className="item-count">{cart?.items.reduce((sum, item) => sum + item.quantity, 0) ?? 0}</span></h2></div><span className="live-label"><span />Live</span></div>
          {cartError && <p className="cart-error" role="status">{cartError}</p>}
          {!cart?.items.length ? (
            <div className="empty-cart"><div className="empty-basket">⌑</div><strong>Your cart is empty</strong><p>Ask Genie to find something you’ll enjoy.</p></div>
          ) : (
            <>
              <div className="cart-items">
                {cart.items.map((item) => (
                  <div className="cart-item" key={item.dish_id}>
                    <div className="dish-thumb" aria-hidden="true">{item.name.slice(0, 1)}</div>
                    <div className="dish-copy"><strong>{item.name}</strong><span>{item.quantity} × {money(item.unit_price)}</span></div>
                    <strong className="line-total">{money(item.line_total)}</strong>
                  </div>
                ))}
              </div>
              <div className="cart-summary"><div><span>Subtotal</span><strong>{money(cart.subtotal)}</strong></div><div><span>Budget</span><span>{money(cart.budget)}</span></div><p>Final total uses the listed subtotal. No extra fee or tax is added.</p></div>
            </>
          )}
          <div className="safety-note"><span>✳</span><p>Food preferences are checked against the available menu tags. Please verify allergy concerns with the restaurant.</p></div>
        </aside>
      </div>
    </main>
  );
}

function PreviewCard({ preview }: { preview: Preview }) {
  return (
    <section className="preview-card" aria-label="Order preview">
      <div className="preview-heading"><div><span className="preview-kicker">Order preview</span><strong>{preview.items.length} {preview.items.length === 1 ? "item" : "items"}</strong></div><span className="preview-badge">Review</span></div>
      <div className="preview-items">
        {preview.items.map((item) => <div className="preview-item" key={item.dish_id}><span>{item.quantity} × {item.name}</span><strong>{money(item.line_total)}</strong></div>)}
      </div>
      <div className="preview-total"><span>Subtotal</span><strong>{money(preview.subtotal)}</strong></div>
      {preview.requires_additional_confirmation && <p className="high-value-note">This subtotal is above ₹2,000 and needs an additional confirmation.</p>}
    </section>
  );
}

function ToolTrace({ calls }: { calls: ToolCall[] }) {
  return (
    <details className="tool-trace">
      <summary><span className="trace-icon">⌘</span>{calls.length} {calls.length === 1 ? "tool call" : "tool calls"}<span className="trace-chevron">⌄</span></summary>
      <div className="trace-list">
        {calls.map((call, index) => <div className="trace-entry" key={`${call.name}-${index}`}><strong>{call.name}</strong><code>{JSON.stringify(call.arguments)}</code></div>)}
      </div>
    </details>
  );
}
