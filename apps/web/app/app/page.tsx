"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

type Group = { id: number; name: string; amount: number };
type Member = { id: number; name: string; paid: boolean };
type Detail = {
  name: string; amount: number; round: number; finished: boolean; ready: boolean;
  beneficiary: string | null; members: Member[];
};

const BTN = "btn-theme btn-theme-sm btn-default-bg text-uppercase";
const METHODS = [
  { id: "cash", label: "Espèces", logo: null },
  { id: "mixx", label: "Mixx by Yas", logo: "/operators/mixx.png" },
  { id: "flooz", label: "Flooz", logo: "/operators/flooz.png" },
];

async function api<T>(url: string, body?: object): Promise<T> {
  const res = await fetch("/api/" + url, body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new Error(typeof data?.detail === "string" ? data.detail : "Vérifiez les champs");
  }
  return res.json();
}

export default function App() {
  const [logged, setLogged] = useState(false);
  const [groups, setGroups] = useState<Group[]>([]);
  const [groupId, setGroupId] = useState<number | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [message, setMessage] = useState("");
  const [answer, setAnswer] = useState("");

  const load = useCallback(async () => {
    if (groupId) setDetail(await api<Detail>(`groups/${groupId}`));
    else {
      setDetail(null);
      setGroups(await api<Group[]>("groups"));
    }
    setLogged(true);
  }, [groupId]);

  // A 401 on first load only means the visitor is not signed in yet
  useEffect(() => { load().catch(() => {}); }, [load]);

  async function run(task: () => Promise<unknown>) {
    setMessage("");
    try { await task(); await load(); }
    catch (error) { setMessage((error as Error).message); }
  }

  function submit(url: (action: string) => string) {
    return (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      const form = event.currentTarget;
      const action = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") ?? "";
      run(async () => {
        await api(url(action), Object.fromEntries(new FormData(form)));
        form.reset();
      });
    };
  }

  const field = (name: string, label: string, type = "text", min?: number) => (
    <input className="form-control margin-b-20" name={name} type={type} placeholder={label}
      aria-label={label} required {...(type === "password" ? { minLength: min } : { min })} />
  );
  const base = `groups/${groupId}`;
  const status = !detail ? "" : detail.finished ? "cycle terminé"
    : detail.beneficiary ? `tour ${detail.round}, pour ${detail.beneficiary}` : "ajoutez des membres";

  // Plain template: deterministic, and no member data is sent to an AI provider
  const late = detail?.finished ? [] : detail?.members.filter((m) => !m.paid) ?? [];
  const reminder = detail && `${detail.name}, tour ${detail.round} : cotisation de `
    + `${detail.amount} F attendue de ${late.map((m) => m.name).join(", ")}. Merci.`;

  return (
    <div className="content-lg container">
      <h2>{detail ? `${detail.name} : ${status}` : "Mes tontines"}</h2>
      <div className="section-seperator" />

      {!logged && (
        <form onSubmit={submit((action) => `auth/${action}`)}>
          {field("email", "E-mail", "email")}
          {field("password", "Mot de passe (10 caractères)", "password", 10)}
          <button className={BTN} value="login">Se connecter</button>{" "}
          <button className={BTN} value="register">Créer un compte</button>
        </form>
      )}

      {logged && !groupId && (
        <>
          <form onSubmit={submit(() => "groups")}>
            {field("name", "Nom du groupe")}
            {field("amount", "Cotisation (F)", "number", 1)}
            <button className={BTN}>Créer le groupe</button>
          </form>
          <table className="table"><tbody>
            {groups.map((g) => (
              <tr key={g.id}><td>
                <button className="btn-link" onClick={() => setGroupId(g.id)}>
                  {g.name} : {g.amount} F
                </button>
              </td></tr>
            ))}
          </tbody></table>
          <button className={BTN} onClick={() => run(async () => {
            await api("auth/logout", {});
            location.reload();
          })}>Se déconnecter</button>
        </>
      )}

      {detail && (
        <>
          <form onSubmit={submit(() => `${base}/members`)}>
            {field("name", "Nom du membre")}
            <button className={BTN}>Ajouter</button>
          </form>
          <table className="table"><tbody>
            {detail.members.map((m, i) => (
              <tr key={m.id}>
                <td>{i + 1}. {m.name} : {m.paid ? "payé" : "en attente"}</td>
                <td>
                  {!m.paid && !detail.finished && METHODS.map((method) => (
                    <button key={method.id} className="btn btn-default" onClick={() => {
                      if (confirm(`${m.name} a payé (${method.label}) ?`))
                        run(() => api(`${base}/members/${m.id}/paid?method=${method.id}`, {}));
                    }}>
                      {/* Official operator logos are supplied in public/operators */}
                      {method.logo ? <img src={method.logo} alt={method.label} height={24} />
                        : method.label}
                    </button>
                  ))}
                </td>
              </tr>
            ))}
          </tbody></table>
          {late.length > 0 && (
            <a className={BTN} target="_blank" rel="noopener noreferrer"
              href={`https://wa.me/?text=${encodeURIComponent(reminder ?? "")}`}>
              Rappeler sur WhatsApp
            </a>
          )}{" "}
          {detail.ready && (
            <button className={BTN} onClick={() => {
              if (confirm("Confirmer le versement ?")) run(() => api(`${base}/payouts`, {}));
            }}>Confirmer le versement</button>
          )}{" "}
          <button className={BTN} onClick={() => { setAnswer(""); setGroupId(null); }}>Mes groupes</button>
        </>
      )}
      {detail && (
        <form onSubmit={(event) => {
          event.preventDefault();
          const body = Object.fromEntries(new FormData(event.currentTarget));
          setAnswer("Recherche…");
          run(async () => {
            const reply = await api<{ answer: string }>(`${base}/ask`, body)
              .catch((error) => { setAnswer(""); throw error; });
            setAnswer(reply.answer);
          });
        }}>
          {field("question", "Posez une question sur ce groupe")}
          <button className={BTN}>Demander</button>
          {/* Rendered as text, never as HTML: model output is untrusted */}
          <p aria-live="polite">{answer}</p>
        </form>
      )}
      <p role="alert">{message}</p>
    </div>
  );
}
