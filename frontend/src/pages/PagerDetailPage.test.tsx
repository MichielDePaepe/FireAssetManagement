import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { toast } from "sonner";
import { api, type LabelPrinter, type PagerDetail } from "@/lib/api";
import { PagerDetailPage } from "./PagerDetailPage";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
vi.mock("@/lib/api", () => ({ api: {
  getPager: vi.fn(), listPrinters: vi.fn(), pagerQrLabelUrl: vi.fn(), printPagerQrLabel: vi.fn(),
} }));
const auth = vi.hoisted(() => ({ isStaff: true }));
vi.mock("@/auth/AuthProvider", () => ({
  useAuth: () => ({ user: { is_staff: auth.isStaff } }),
}));

const pager: PagerDetail = {
  id: 1, serial_number: "SN-123", managed_object: { id: 1, kind: "pager" },
  type: { id: 1, name: "Swissphone s.QUAD X35" }, fireplan_id: 123,
  fireplan_qr_url: "https://example.test/qr", created_at: "2026-11-13T10:00:00Z",
  updated_at: "2026-11-13T10:00:00Z",
  assignment: { vector: "A TEST", vehicle: "A90", post: "Heli", ric_codes: [
    { id: 1, ric_code: "123", adc_code: "456", alias: "A TEST" },
  ] },
};
const printer: LabelPrinter = {
  id: 1, name: "Brother 1", manufacturer: "Brother", model: "PT-P900W", ip_address: "192.0.2.1",
  port: 9100, created_at: "", updated_at: "",
};
function renderPage() {
  render(<MemoryRouter initialEntries={["/pagers/1"]}>
    <Routes><Route path="/pagers/:pagerId" element={<PagerDetailPage />} /></Routes>
  </MemoryRouter>);
}

describe("PagerDetailPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    auth.isStaff = true;
    vi.mocked(api.getPager).mockResolvedValue(pager);
    vi.mocked(api.pagerQrLabelUrl).mockReturnValue("/api/pagers/1/qr-label/");
    vi.mocked(api.listPrinters).mockResolvedValue([printer]);
    vi.mocked(api.printPagerQrLabel).mockResolvedValue({ status: "sent", detail: "Label verzonden." });
  });

  it("shows detail and prints directly to the single printer", async () => {
    const user = userEvent.setup();
    renderPage();
    expect(await screen.findByRole("heading", { name: "Pager SN-123" })).toBeVisible();
    expect(screen.getByText("A90")).toBeVisible();
    expect(screen.getByText("123 / 456 · A TEST")).toBeVisible();
    expect(screen.getByRole("img", { name: "QR-code pager SN-123" })).toHaveAttribute("src", "/api/pagers/1/qr-label/");
    const button = screen.getByRole("button", { name: "QR-label printen" });
    await waitFor(() => expect(button).toBeEnabled());
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    await user.click(button);
    expect(api.printPagerQrLabel).toHaveBeenCalledWith(1, 1);
    expect(toast.success).toHaveBeenCalledWith("Label verzonden.");
  });

  it("requires selection for multiple printers", async () => {
    vi.mocked(api.listPrinters).mockResolvedValue([printer, { ...printer, id: 2, name: "Brother 2" }]);
    const user = userEvent.setup();
    renderPage();
    const select = await screen.findByRole("combobox", { name: "Labelprinter" });
    const button = screen.getByRole("button", { name: "QR-label printen" });
    expect(button).toBeDisabled();
    expect(screen.getByRole("option", { name: "Brother 2" })).toBeEnabled();
    await user.selectOptions(select, "1");
    await user.click(button);
    expect(api.printPagerQrLabel).toHaveBeenCalledWith(1, 1);
  });

  it("disables printing without a printer", async () => {
    vi.mocked(api.listPrinters).mockResolvedValue([]);
    renderPage();
    expect(await screen.findByText("Geen labelprinter geconfigureerd.")).toBeVisible();
    expect(screen.getByRole("button", { name: "QR-label printen" })).toBeDisabled();
  });

  it("shows missing QR without loading printers", async () => {
    vi.mocked(api.getPager).mockResolvedValue({ ...pager, fireplan_qr_url: null });
    renderPage();
    expect(await screen.findByText("Geen FirePlan-QR-code beschikbaar voor deze pager.")).toBeVisible();
    expect(api.listPrinters).not.toHaveBeenCalled();
  });

  it("keeps printing staff-only", async () => {
    auth.isStaff = false;
    renderPage();
    expect(await screen.findByRole("img")).toBeVisible();
    expect(screen.queryByRole("button", { name: "QR-label printen" })).not.toBeInTheDocument();
    expect(api.listPrinters).not.toHaveBeenCalled();
  });

  it("reports printing failure without success", async () => {
    vi.mocked(api.printPagerQrLabel).mockRejectedValue(new Error("Printer offline"));
    const user = userEvent.setup();
    renderPage();
    const button = await screen.findByRole("button", { name: "QR-label printen" });
    await waitFor(() => expect(button).toBeEnabled());
    await user.click(button);
    expect(toast.error).toHaveBeenCalledWith("Printer offline");
    expect(toast.success).not.toHaveBeenCalled();
  });
});
