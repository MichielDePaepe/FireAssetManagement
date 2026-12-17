import { useEffect, useState, type ReactNode } from "react";
import { ArrowLeft, Printer } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { useAuth } from "@/auth/AuthProvider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type LabelPrinter, type PagerDetail } from "@/lib/api";

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <div className="space-y-1">
    <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
    <dd className="break-words text-sm">{children ?? "—"}</dd>
  </div>;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("nl-BE", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function QrLabelCard({ pager, isStaff }: { pager: PagerDetail; isStaff: boolean }) {
  const [printers, setPrinters] = useState<LabelPrinter[] | null>(null);
  const [printerError, setPrinterError] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [printing, setPrinting] = useState(false);
  const [imageError, setImageError] = useState(false);
  const hasQr = Boolean(pager.fireplan_qr_url);

  useEffect(() => {
    if (!isStaff || !hasQr) return;
    let active = true;
    void api.listPrinters()
      .then((result) => { if (active) setPrinters(result); })
      .catch((reason: unknown) => {
        if (active) setPrinterError(reason instanceof Error ? reason.message : "Printers laden is niet gelukt.");
      });
    return () => { active = false; };
  }, [isStaff, hasQr]);

  const selected = printers?.length === 1 ? printers[0] : printers?.find((item) => String(item.id) === selectedId);

  async function print() {
    if (!selected || printing || !hasQr) return;
    setPrinting(true);
    try {
      const result = await api.printPagerQrLabel(pager.id, selected.id);
      toast.success(result.detail);
    } catch (reason) {
      toast.error(reason instanceof Error ? reason.message : "Afdrukken mislukt.");
    } finally {
      setPrinting(false);
    }
  }

  return <Card className="rounded-none">
    <CardHeader>
      <CardTitle>QR-code</CardTitle>
      <CardDescription>Label · 18 × 18 mm · 360 dpi</CardDescription>
    </CardHeader>
    <CardContent>
      {!hasQr ? <p className="text-sm text-muted-foreground">Geen FirePlan-QR-code beschikbaar voor deze pager.</p> :
        <div className="flex flex-col items-start gap-5 sm:flex-row sm:items-center">
          {imageError ? <p role="alert" className="text-sm text-red-700">QR-afbeelding laden is niet gelukt.</p> :
            <img className="h-48 w-48 max-w-full object-contain [image-rendering:pixelated]" src={api.pagerQrLabelUrl(pager.id)} alt={`QR-code pager ${pager.serial_number}`} width={255} height={255} onError={() => setImageError(true)} />}
          {isStaff && <div className="flex min-w-0 flex-col items-start gap-3">
            {printerError ? <p role="alert" className="text-sm text-red-700">{printerError}</p> :
              printers === null ? <p role="status" className="text-sm text-muted-foreground">Printers laden…</p> :
              printers.length === 0 ? <p className="text-sm text-muted-foreground">Geen labelprinter geconfigureerd.</p> :
              <>
                {printers.length === 1 ? <p className="text-sm text-muted-foreground">{printers[0].name}</p> :
                  <label className="space-y-1 text-sm font-medium">
                    Labelprinter
                    <select className="flex h-10 w-full border bg-background px-3 text-sm" value={selectedId} onChange={(event) => setSelectedId(event.target.value)} disabled={printing}>
                      <option value="">Kies een printer</option>
                      {printers.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                    </select>
                  </label>}
              </>}
            <p className="text-sm text-muted-foreground">Plaats 18 mm tape voor het afdrukken.</p>
            <Button type="button" className="rounded-none" disabled={!selected || printing || imageError} onClick={() => void print()}>
              <Printer className="h-4 w-4" />{printing ? "Afdrukken…" : "QR-label printen"}
            </Button>
          </div>}
        </div>}
    </CardContent>
  </Card>;
}

function PagerDetailContent({ pagerId }: { pagerId: string }) {
  const { user } = useAuth();
  const isStaff = Boolean(user?.is_staff);
  const [pager, setPager] = useState<PagerDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void api.getPager(Number(pagerId))
      .then((result) => { if (active) setPager(result); })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Pagergegevens laden is niet gelukt.");
      });
    return () => { active = false; };
  }, [pagerId]);

  return <div className="mx-auto max-w-5xl space-y-7">
    <Button variant="ghost" asChild className="-ml-3"><Link to="/pagers"><ArrowLeft className="h-4 w-4" />Terug naar pagers</Link></Button>
    {error ? <div role="alert" className="border-l-2 border-red-500 bg-red-50 p-4 text-sm text-red-800">{error}</div> :
      !pager ? <p role="status" className="py-8 text-sm text-muted-foreground">Pagergegevens laden…</p> :
      <>
        <header>
          <p className="text-sm font-medium text-primary">Assetbeheer · Pager</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">Pager {pager.serial_number}</h1>
          <p className="mt-2 text-sm text-muted-foreground">{pager.type.name}</p>
        </header>
        <Card className="rounded-none">
          <CardHeader><CardTitle>Pagergegevens</CardTitle><CardDescription>Identificatie en registratie</CardDescription></CardHeader>
          <CardContent><dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            <Field label="Serienummer"><span className="font-mono">{pager.serial_number}</span></Field>
            <Field label="Type">{pager.type.name}</Field>
            <Field label="FirePlan-ID">{pager.fireplan_id}</Field>
            <Field label="FirePlan-QR">{pager.fireplan_qr_url ? <a className="underline" href={pager.fireplan_qr_url} target="_blank" rel="noreferrer">Open bron-QR</a> : null}</Field>
            <Field label="Geregistreerd">{formatDate(pager.created_at)}</Field>
            <Field label="Laatst bijgewerkt">{formatDate(pager.updated_at)}</Field>
            {isStaff && <>
              <Field label="Vector">{pager.assignment?.vector}</Field>
              <Field label="Voertuig">{pager.assignment?.vehicle}</Field>
              <Field label="Post">{pager.assignment?.post}</Field>
              <Field label="RiC / AdC (via vector)">{pager.assignment?.ric_codes.length ? <ul className="space-y-1">{pager.assignment.ric_codes.map((code) => <li key={code.id}>{code.ric_code} / {code.adc_code} · {code.alias}</li>)}</ul> : null}</Field>
            </>}
          </dl></CardContent>
        </Card>
        <QrLabelCard pager={pager} isStaff={isStaff} />
      </>}
  </div>;
}

export function PagerDetailPage() {
  const { pagerId = "" } = useParams();
  return <PagerDetailContent key={pagerId} pagerId={pagerId} />;
}
