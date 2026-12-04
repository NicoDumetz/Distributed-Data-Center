import AutoAwesomeRoundedIcon from "@mui/icons-material/AutoAwesomeRounded";
import BoltRoundedIcon from "@mui/icons-material/BoltRounded";
import EmailRoundedIcon from "@mui/icons-material/EmailRounded";
import FavoriteRoundedIcon from "@mui/icons-material/FavoriteRounded";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import LayersRoundedIcon from "@mui/icons-material/LayersRounded";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import { useState } from "react";

import { Button } from "../../components/Button";
import { Icon } from "../../components/Icon";
import { Input } from "../../components/Input";
import { Modal } from "../../components/Modal";
import { Segment } from "../../components/Segment";
import { Tag } from "../../components/Tag";

const segmentOptions = [
  {
    label: "Rapide",
    value: "fast",
    icon: <BoltRoundedIcon fontSize="small" />,
  },
  {
    label: "UI",
    value: "ui",
    icon: <LayersRoundedIcon fontSize="small" />,
  },
  {
    label: "Config",
    value: "config",
    icon: <TuneRoundedIcon fontSize="small" />,
  },
] as const;

export default function Home() {
  const [segmentValue, setSegmentValue] = useState<string>(segmentOptions[0].value);
  const [modalOpen, setModalOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  return (
    <main className="min-h-screen bg-[radial-gradient(circle_at_top,_rgba(39,0,180,0.18),_transparent_40%),linear-gradient(180deg,_#f7f7fb_0%,_#ffffff_45%,_#f3f4f6_100%)] px-6 py-10 text-slate-900">
      <section className="mx-auto flex w-full max-w-5xl flex-col gap-8 rounded-[2rem] border border-white/80 bg-white/85 p-8 shadow-[0_30px_80px_rgba(15,23,42,0.12)] backdrop-blur">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <Tag
              className="mb-4"
              icon={<AutoAwesomeRoundedIcon fontSize="small" />}
              text="Base helpers et composants initialises"
              tone="primary"
            />
            <h1 className="text-4xl font-semibold tracking-tight text-slate-950 md:text-5xl">
              Template React propre, helpers locaux, composants recables.
            </h1>
            <p className="mt-4 max-w-xl text-lg leading-8 text-slate-600">
              Garde ta convention dossier puis <code>index</code>, ajoute tes vues dans
              <code> src/view</code> et branche-les dans <code>src/router.tsx</code>.
            </p>
          </div>

          <Segment
            iconPosition="left"
            onChange={setSegmentValue}
            options={[...segmentOptions]}
            value={segmentValue}
          />
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <article className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
            <p className="text-sm font-medium uppercase tracking-[0.25em] text-slate-400">Helpers</p>
            <p className="mt-3 text-base leading-7 text-slate-700">
              <code>cn</code>, <code>noop</code>, <code>isPromise</code> et
              <code> setBodyScrollLocked</code> sont prets pour les composants du socle.
            </p>
          </article>
          <article className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
            <p className="text-sm font-medium uppercase tracking-[0.25em] text-slate-400">Composants</p>
            <p className="mt-3 text-base leading-7 text-slate-700">
              <code>Button</code>, <code>Modal</code>, <code>Segment</code> et
              <code> Icon</code> utilisent maintenant des imports locaux et compilent.
            </p>
          </article>
          <article className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
            <p className="text-sm font-medium uppercase tracking-[0.25em] text-slate-400">Mode</p>
            <p className="mt-3 text-base leading-7 text-slate-700">
              Segment actif: <span className="font-semibold text-primary">{segmentValue}</span>
            </p>
          </article>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Tag
            icon={<BoltRoundedIcon fontSize="small" />}
            text="Tag gauche"
            tone="secondary"
          />
          <Tag
            icon={<FavoriteRoundedIcon fontSize="small" />}
            iconPosition="right"
            text="Tag droite"
            tone="tertiary"
          />
          <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2 text-slate-700">
            <Icon color="primary" icon={<InfoOutlinedIcon />} />
            <span className="text-sm font-medium">Usage direct du composant Icon</span>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <p className="mb-4 text-sm font-medium uppercase tracking-[0.25em] text-slate-400">Input</p>
            <div className="space-y-4">
              <Input
                label="Email"
                onChange={setEmail}
                placeholder="hello@template.dev"
                rules={[
                  (value) => (!value.includes("@") ? "Email invalide" : undefined),
                ]}
                start={<EmailRoundedIcon />}
                type="email"
                value={email}
              />
              <Input
                label="Password"
                onChange={setPassword}
                onEnter={() => setModalOpen(true)}
                placeholder="Tape entree pour ouvrir la modale"
                rules={[
                  (value) => (value.length < 6 ? "6 caracteres minimum" : undefined),
                ]}
                type="password"
                value={password}
              />
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
            <p className="mb-4 text-sm font-medium uppercase tracking-[0.25em] text-slate-400">Preview</p>
            <p className="text-base leading-7 text-slate-700">
              Cette zone appelle tous les composants du kit sur la page pour montrer leur usage
              minimal dans un vrai écran.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <Button
            icon={<BoltRoundedIcon fontSize="small" />}
            label="Ouvrir la modale"
            onClick={() => setModalOpen(true)}
          />
          <Button
            color="secondary"
            label="Action outline"
            variant="outline"
          />
          <Button
            color="tertiary"
            icon={<LayersRoundedIcon fontSize="small" />}
            variant="ghost"
          />
        </div>
      </section>

      <Modal open={modalOpen} setOpen={setModalOpen}>
        <div className="space-y-4 pr-8">
          <h2 className="text-2xl font-semibold text-slate-950">Socle initialise</h2>
          <p className="text-base leading-7 text-slate-600">
            Les composants ont ete corriges pour utiliser les helpers locaux du projet et
            l’arborescence suit la convention dossier puis <code>index</code>.
          </p>
          <Tag
            icon={<AutoAwesomeRoundedIcon fontSize="small" />}
            text="Exemple de Tag dans la modale"
            tone="neutral"
          />
          <Button
            color="primary"
            label="Fermer"
            onClick={() => setModalOpen(false)}
          />
        </div>
      </Modal>
    </main>
  );
}
