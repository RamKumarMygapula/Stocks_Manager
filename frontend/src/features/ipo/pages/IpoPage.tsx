import { useCallback, useEffect, useMemo, useState } from "react";

import {
    Alert,
    Box,
    Button,
    Chip,
    CircularProgress,
    Dialog,
    DialogActions,
    DialogContent,
    DialogTitle,
    Divider,
    IconButton,
    MenuItem,
    Paper,
    Select,
    Stack,
    Tab,
    Table,
    TableBody,
    TableCell,
    TableContainer,
    TableHead,
    TableRow,
    Tabs,
    TextField,
    Tooltip,
    Typography,
} from "@mui/material";

import RefreshIcon from "@mui/icons-material/Refresh";
import AddIcon from "@mui/icons-material/Add";
import EditIcon from "@mui/icons-material/Edit";
import DeleteIcon from "@mui/icons-material/Delete";
import BookmarkAddOutlinedIcon from "@mui/icons-material/BookmarkAddOutlined";
import BookmarkRemoveOutlinedIcon from "@mui/icons-material/BookmarkRemoveOutlined";
import SaveOutlinedIcon from "@mui/icons-material/SaveOutlined";
import NoteAltOutlinedIcon from "@mui/icons-material/NoteAltOutlined";

import axios from "axios";


/* ============================================================
   TYPES
   ============================================================ */

type AllotmentStatus =
    | "pending"
    | "allotted"
    | "not_allotted";

type IpoGmp = {
    value?: number | null;
    min?: number | null;
    max?: number | null;
    source?: string | null;
    confidence?: string | null;
    updated_at?: string | null;
};

type UpcomingIPO = {
    id: string;
    name: string;
    symbol?: string | null;
    board?: string | null;
    status?: string | null;
    open_date?: string | null;
    close_date?: string | null;
    listing_date?: string | null;
    price_min?: number | null;
    price_max?: number | null;
    lot_size?: number | null;
    gmp?: IpoGmp | number | null;
};

type IPOApplication = {
    id: string;
    ipo_id: string;
    ipo_name: string;
    applied_date: string;
    lots_applied: number;
    lot_size: number;
    price_per_share: number;
    allotment_status: AllotmentStatus | string;
    lots_allotted?: number | null;
    listing_price?: number | null;
    listing_date?: string | null;
    notes?: string | null;
    shares_applied?: number | null;
    application_amount?: number | null;
    shares_allotted?: number | null;
    allotted_amount?: number | null;
    listing_profit_loss?: number | null;
};

type ApplicationForm = {
    ipo_id: string;
    ipo_name: string;
    applied_date: string;
    lots_applied: number;
    lot_size: number;
    price_per_share: number;
    allotment_status: AllotmentStatus;
    lots_allotted: number | null;
    listing_price: number | null;
    listing_date: string;
    notes: string;
};

type PageTab = "upcoming" | "applied" | "watchlist";
type IpoFilter = "all" | "mainboard" | "sme";

type NotesStorage = {
    text: string;
    savedAt: string | null;
};

const API_BASE_URL = "http://127.0.0.1:8000";

const NOTES_STORAGE_KEY = "stock-manager-ipo-notes";
const WATCHLIST_STORAGE_KEY = "stock-manager-ipo-watchlist";

const TODAY = new Date().toISOString().slice(0, 10);

const EMPTY_FORM: ApplicationForm = {
    ipo_id: "",
    ipo_name: "",
    applied_date: TODAY,
    lots_applied: 1,
    lot_size: 1,
    price_per_share: 0,
    allotment_status: "pending",
    lots_allotted: null,
    listing_price: null,
    listing_date: "",
    notes: "",
};


/* ============================================================
   HELPERS
   ============================================================ */

const formatCurrency = (
    value: number | null | undefined,
): string => {
    if (value === null || value === undefined || !Number.isFinite(value)) {
        return "—";
    }

    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2,
    }).format(value);
};


const formatNumber = (
    value: number | null | undefined,
): string => {
    if (value === null || value === undefined || !Number.isFinite(value)) {
        return "—";
    }

    return new Intl.NumberFormat("en-IN", {
        maximumFractionDigits: 2,
    }).format(value);
};


const formatDate = (
    value: string | null | undefined,
): string => {
    if (!value) {
        return "—";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return value;
    }

    return date.toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        timeZone: "UTC",
    });
};


const getGmpValue = (
    gmp: UpcomingIPO["gmp"],
): number | null => {
    if (typeof gmp === "number") {
        return Number.isFinite(gmp) ? gmp : null;
    }

    if (gmp && typeof gmp.value === "number") {
        return Number.isFinite(gmp.value) ? gmp.value : null;
    }

    return null;
};


const getBoard = (ipo: UpcomingIPO): "mainboard" | "sme" | "unknown" => {
    const board = (ipo.board ?? "").toLowerCase();

    if (
        board.includes("mainboard") ||
        board.includes("main board")
    ) {
        return "mainboard";
    }

    if (
        board.includes("sme") ||
        board.includes("mse") ||
        board.includes("small")
    ) {
        return "sme";
    }

    return "unknown";
};


const getIpoStatus = (ipo: UpcomingIPO): string => {
    const rawStatus = (ipo.status ?? "").toLowerCase();

    if (rawStatus.includes("withdraw")) {
        return "Withdrawn";
    }

    if (rawStatus.includes("list")) {
        return "Listed";
    }

    if (rawStatus.includes("close")) {
        return "Closed";
    }

    if (rawStatus.includes("upcoming")) {
        return "Upcoming";
    }

    if (rawStatus.includes("open")) {
        return "Open";
    }

    const today = TODAY;

    if (ipo.open_date && ipo.close_date) {
        if (today < ipo.open_date.slice(0, 10)) {
            return "Upcoming";
        }

        if (today <= ipo.close_date.slice(0, 10)) {
            return "Open";
        }

        return "Closed";
    }

    if (ipo.close_date && today > ipo.close_date.slice(0, 10)) {
        return "Closed";
    }

    return ipo.status || "Upcoming";
};


const getStatusColor = (
    status: string,
): "success" | "warning" | "error" | "default" | "info" => {
    const normalized = status.toLowerCase();

    if (normalized === "open" || normalized === "allotted") {
        return "success";
    }

    if (
        normalized === "upcoming" ||
        normalized === "pending" ||
        normalized === "allotment pending"
    ) {
        return "warning";
    }

    if (
        normalized === "closed" ||
        normalized === "listed" ||
        normalized === "not allotted"
    ) {
        return "info";
    }

    if (normalized === "withdrawn") {
        return "error";
    }

    return "default";
};


const getAllotmentLabel = (status: string): string => {
    switch (status) {
        case "allotted":
            return "Allotted";
        case "not_allotted":
            return "Not Allotted";
        default:
            return "Allotment Pending";
    }
};


const getApplicationAmount = (application: IPOApplication): number => {
    if (typeof application.application_amount === "number") {
        return application.application_amount;
    }

    return (
        Number(application.lots_applied || 0) *
        Number(application.lot_size || 0) *
        Number(application.price_per_share || 0)
    );
};


const getSharesApplied = (application: IPOApplication): number => {
    if (typeof application.shares_applied === "number") {
        return application.shares_applied;
    }

    return (
        Number(application.lots_applied || 0) *
        Number(application.lot_size || 0)
    );
};


const getProfitLoss = (application: IPOApplication): number | null => {
    if (typeof application.listing_profit_loss === "number") {
        return application.listing_profit_loss;
    }

    if (
        application.listing_price == null ||
        application.lots_allotted == null ||
        application.lots_allotted <= 0
    ) {
        return null;
    }

    const allottedShares =
        application.lots_allotted * application.lot_size;

    return (
        (application.listing_price - application.price_per_share) *
        allottedShares
    );
};


const readNotes = (): NotesStorage => {
    try {
        const stored = localStorage.getItem(NOTES_STORAGE_KEY);

        if (!stored) {
            return { text: "", savedAt: null };
        }

        const parsed = JSON.parse(stored) as NotesStorage;

        return {
            text: typeof parsed.text === "string" ? parsed.text : "",
            savedAt: parsed.savedAt ?? null,
        };
    } catch {
        return { text: "", savedAt: null };
    }
};


const readWatchlist = (): UpcomingIPO[] => {
    try {
        const stored = localStorage.getItem(WATCHLIST_STORAGE_KEY);

        if (!stored) {
            return [];
        }

        const parsed: unknown = JSON.parse(stored);

        return Array.isArray(parsed) ? (parsed as UpcomingIPO[]) : [];
    } catch {
        return [];
    }
};


/* ============================================================
   SUMMARY TILE
   ============================================================ */

type SummaryTileProps = {
    title: string;
    value: string;
    subtitle: string;
    accent: string;
};

const SummaryTile = ({
    title,
    value,
    subtitle,
    accent,
}: SummaryTileProps) => (
    <Paper
        elevation={2}
        sx={{
            p: 2,
            borderRadius: 2.5,
            borderLeft: `5px solid ${accent}`,
            minWidth: 0,
            height: "100%",
        }}
    >
        <Typography
            variant="body2"
            color="text.secondary"
            fontWeight={600}
            sx={{ mb: 1 }}
        >
            {title}
        </Typography>

        <Typography
            variant="h6"
            fontWeight={700}
            sx={{
                fontSize: { xs: "1.15rem", md: "1.35rem" },
                overflowWrap: "anywhere",
            }}
        >
            {value}
        </Typography>

        <Typography variant="caption" color="text.secondary">
            {subtitle}
        </Typography>
    </Paper>
);


/* ============================================================
   MAIN PAGE
   ============================================================ */

const IpoPage = () => {
    const [activeTab, setActiveTab] = useState<PageTab>("upcoming");

    const [ipos, setIpos] = useState<UpcomingIPO[]>([]);
    const [applications, setApplications] = useState<IPOApplication[]>([]);

    const [loading, setLoading] = useState(true);
    const [refreshing, setRefreshing] = useState(false);
    const [savingApplication, setSavingApplication] = useState(false);

    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");

    const [filter, setFilter] = useState<IpoFilter>("all");
    const [search, setSearch] = useState("");

    const [notes, setNotes] = useState<NotesStorage>(readNotes);
    const [notesDraft, setNotesDraft] = useState(() => readNotes().text);
    const [notesSaved, setNotesSaved] = useState(true);

    const [watchlist, setWatchlist] = useState<UpcomingIPO[]>(readWatchlist);

    const [dialogOpen, setDialogOpen] = useState(false);
    const [editingApplicationId, setEditingApplicationId] = useState<string | null>(
        null,
    );
    const [selectedApplicationId, setSelectedApplicationId] = useState("");

    const [form, setForm] = useState<ApplicationForm>(EMPTY_FORM);


    /* ========================================================
       LOAD DATA
       ======================================================== */

    const loadData = useCallback(async (showSpinner = true) => {
        if (showSpinner) {
            setLoading(true);
        }

        setError("");

        try {
            const [upcomingResponse, appliedResponse] = await Promise.all([
                axios.get(`${API_BASE_URL}/api/ipos/upcoming`),
                axios.get(`${API_BASE_URL}/api/ipos/applied`),
            ]);

            const upcomingPayload = upcomingResponse.data;
            const appliedPayload = appliedResponse.data;

            const upcomingList: UpcomingIPO[] = Array.isArray(upcomingPayload)
                ? upcomingPayload
                : upcomingPayload?.ipos ?? [];

            const appliedList: IPOApplication[] = Array.isArray(appliedPayload)
                ? appliedPayload
                : appliedPayload?.applications ?? [];

            setIpos(upcomingList);
            setApplications(appliedList);

            setWatchlist((current) => {
                const latestById = new Map(
                    upcomingList.map((ipo) => [ipo.id, ipo]),
                );

                const merged = current.map(
                    (savedIpo) => latestById.get(savedIpo.id) ?? savedIpo,
                );

                return merged;
            });
        } catch (err) {
            console.error("Failed to load IPO data:", err);
            setError(
                "Unable to load IPO data. Check that the FastAPI backend is running.",
            );
        } finally {
            setLoading(false);
        }
    }, []);


    useEffect(() => {
        void loadData();
    }, [loadData]);


    useEffect(() => {
        try {
            localStorage.setItem(
                WATCHLIST_STORAGE_KEY,
                JSON.stringify(watchlist),
            );
        } catch (err) {
            console.error("Unable to save IPO watchlist:", err);
        }
    }, [watchlist]);


    /* ========================================================
       REFRESH
       ======================================================== */

    const handleRefresh = async () => {
        setRefreshing(true);
        setError("");
        setSuccess("");

        try {
            await axios.post(`${API_BASE_URL}/api/ipos/refresh`);
            await loadData(false);
            setSuccess("Upcoming IPO data refreshed.");
        } catch (err) {
            console.error("IPO refresh failed:", err);
            setError("Unable to refresh IPO data. Please try again.");
        } finally {
            setRefreshing(false);
        }
    };


    /* ========================================================
       FILTERED IPO DATA
       ======================================================== */

    const filteredIpos = useMemo(() => {
        const query = search.trim().toLowerCase();

        return ipos.filter((ipo) => {
            const board = getBoard(ipo);

            const matchesFilter =
                filter === "all" ||
                (filter === "mainboard" && board === "mainboard") ||
                (filter === "sme" && board === "sme");

            const matchesSearch =
                !query ||
                ipo.name.toLowerCase().includes(query) ||
                (ipo.symbol ?? "").toLowerCase().includes(query);

            return matchesFilter && matchesSearch;
        });
    }, [ipos, filter, search]);


    /* ========================================================
       SUMMARY METRICS
       ======================================================== */

    const openCount = ipos.filter(
        (ipo) => getIpoStatus(ipo) === "Open",
    ).length;

    const totalInvested = applications.reduce(
        (total, application) => total + getApplicationAmount(application),
        0,
    );

    const allottedApplications = applications.filter(
        (application) => application.allotment_status === "allotted",
    );

    const totalProfitLoss = applications.reduce(
        (total, application) => total + (getProfitLoss(application) ?? 0),
        0,
    );


    /* ========================================================
       NOTES
       ======================================================== */

    const saveNotes = () => {
        const nextNotes: NotesStorage = {
            text: notesDraft,
            savedAt: new Date().toISOString(),
        };

        try {
            localStorage.setItem(NOTES_STORAGE_KEY, JSON.stringify(nextNotes));
            setNotes(nextNotes);
            setNotesSaved(true);
            setSuccess("IPO notes saved.");
        } catch (err) {
            console.error("Unable to save IPO notes:", err);
            setError("Unable to save notes in this browser.");
        }
    };


    /* ========================================================
       WATCHLIST
       ======================================================== */

    const isInWatchlist = (ipoId: string) =>
        watchlist.some((ipo) => ipo.id === ipoId);


    const addToWatchlist = (ipo: UpcomingIPO) => {
        setWatchlist((current) => {
            if (current.some((item) => item.id === ipo.id)) {
                return current;
            }

            return [...current, ipo];
        });

        setSuccess(`${ipo.name} added to your Watchlist.`);
        setError("");
    };


    const removeFromWatchlist = (ipoId: string) => {
        setWatchlist((current) => current.filter((ipo) => ipo.id !== ipoId));
        setSuccess("IPO removed from Watchlist.");
    };


    /* ========================================================
       APPLICATION DIALOG
       ======================================================== */

    const openAddDialog = (ipo?: UpcomingIPO) => {
        setEditingApplicationId(null);
        setError("");
        setSuccess("");

        if (ipo) {
            setForm({
                ...EMPTY_FORM,
                ipo_id: ipo.id,
                ipo_name: ipo.name,
                applied_date: TODAY,
                lot_size: ipo.lot_size && ipo.lot_size > 0 ? ipo.lot_size : 1,
                price_per_share:
                    ipo.price_max ?? ipo.price_min ?? 0,
            });
        } else {
            setForm({ ...EMPTY_FORM });
        }

        setDialogOpen(true);
    };


    const openEditDialog = () => {
        const application = applications.find(
            (item) => item.id === selectedApplicationId,
        );

        if (!application) {
            setError("Select an application to edit.");
            return;
        }

        setEditingApplicationId(application.id);

        setForm({
            ipo_id: application.ipo_id,
            ipo_name: application.ipo_name,
            applied_date: application.applied_date || TODAY,
            lots_applied: application.lots_applied ?? 1,
            lot_size: application.lot_size ?? 1,
            price_per_share: application.price_per_share ?? 0,
            allotment_status:
                application.allotment_status === "allotted"
                    ? "allotted"
                    : application.allotment_status === "not_allotted"
                      ? "not_allotted"
                      : "pending",
            lots_allotted: application.lots_allotted ?? null,
            listing_price: application.listing_price ?? null,
            listing_date: application.listing_date ?? "",
            notes: application.notes ?? "",
        });

        setError("");
        setSuccess("");
        setDialogOpen(true);
    };


    const closeDialog = () => {
        setDialogOpen(false);
        setEditingApplicationId(null);
    };


    const handleFormChange = (
        field: keyof ApplicationForm,
        value: string | number | null,
    ) => {
        setForm((current) => {
            const updated = { ...current, [field]: value };

            if (field === "ipo_id") {
                const selectedIpo = ipos.find((ipo) => ipo.id === value);

                if (selectedIpo) {
                    updated.ipo_name = selectedIpo.name;
                    updated.lot_size =
                        selectedIpo.lot_size && selectedIpo.lot_size > 0
                            ? selectedIpo.lot_size
                            : current.lot_size;

                    updated.price_per_share =
                        selectedIpo.price_max ??
                        selectedIpo.price_min ??
                        current.price_per_share;
                }
            }

            return updated;
        });
    };


    const saveApplication = async () => {
        if (!form.ipo_name.trim()) {
            setError("Please select an IPO or enter an IPO name.");
            return;
        }

        if (
            !Number.isFinite(Number(form.lots_applied)) ||
            Number(form.lots_applied) < 1
        ) {
            setError("Lots applied must be at least 1.");
            return;
        }

        if (
            !Number.isFinite(Number(form.lot_size)) ||
            Number(form.lot_size) < 1
        ) {
            setError("Lot size must be at least 1.");
            return;
        }

        if (
            !Number.isFinite(Number(form.price_per_share)) ||
            Number(form.price_per_share) <= 0
        ) {
            setError("Price per share must be greater than zero.");
            return;
        }

        if (
            form.lots_allotted !== null &&
            Number(form.lots_allotted) < 0
        ) {
            setError("Lots allotted cannot be negative.");
            return;
        }

        const payload = {
            ipo_id: form.ipo_id || `manual-${Date.now()}`,
            ipo_name: form.ipo_name.trim(),
            applied_date: form.applied_date || TODAY,
            lots_applied: Number(form.lots_applied),
            lot_size: Number(form.lot_size),
            price_per_share: Number(form.price_per_share),
            allotment_status: form.allotment_status,
            lots_allotted:
                form.lots_allotted === null ||
                form.lots_allotted === undefined ||
                form.lots_allotted === ("" as unknown as number)
                    ? null
                    : Number(form.lots_allotted),
            listing_price:
                form.listing_price === null ||
                form.listing_price === undefined ||
                form.listing_price === ("" as unknown as number)
                    ? null
                    : Number(form.listing_price),
            listing_date: form.listing_date || null,
            notes: form.notes.trim() || null,
        };

        setSavingApplication(true);
        setError("");
        setSuccess("");

        try {
            if (editingApplicationId) {
                await axios.put(
                    `${API_BASE_URL}/api/ipos/applied/${editingApplicationId}`,
                    payload,
                );

                setSuccess("IPO application updated successfully.");
            } else {
                await axios.post(
                    `${API_BASE_URL}/api/ipos/applied`,
                    payload,
                );

                setSuccess("IPO application added successfully.");
            }

            closeDialog();
            setSelectedApplicationId("");
            await loadData(false);
            setActiveTab("applied");
        } catch (err) {
            console.error("Failed to save IPO application:", err);
            setError(
                "Unable to save the application. Check the required fields and backend response.",
            );
        } finally {
            setSavingApplication(false);
        }
    };


    const deleteApplication = async (application: IPOApplication) => {
        const confirmed = window.confirm(
            `Delete the application for "${application.ipo_name}"?`,
        );

        if (!confirmed) {
            return;
        }

        setError("");
        setSuccess("");

        try {
            await axios.delete(
                `${API_BASE_URL}/api/ipos/applied/${application.id}`,
            );

            setApplications((current) =>
                current.filter((item) => item.id !== application.id),
            );

            if (selectedApplicationId === application.id) {
                setSelectedApplicationId("");
            }

            setSuccess("IPO application deleted.");
            await loadData(false);
        } catch (err) {
            console.error("Failed to delete IPO application:", err);
            setError("Unable to delete the application.");
        }
    };


    const applyToIpo = async (ipo: UpcomingIPO) => {
        const status = getIpoStatus(ipo);

        if (status === "Closed" || status === "Listed" || status === "Withdrawn") {
            setError(`Applications are not available for ${ipo.name} (${status}).`);
            return;
        }

        const lotSize = ipo.lot_size && ipo.lot_size > 0 ? ipo.lot_size : 1;
        const price = ipo.price_max ?? ipo.price_min ?? 0;

        if (price <= 0) {
            setError(
                `A valid price is unavailable for ${ipo.name}. Use Add Application to enter it manually.`,
            );
            return;
        }

        setError("");
        setSuccess("");

        try {
            await axios.post(`${API_BASE_URL}/api/ipos/applied`, {
                ipo_id: ipo.id,
                ipo_name: ipo.name,
                applied_date: TODAY,
                lots_applied: 1,
                lot_size: lotSize,
                price_per_share: price,
                allotment_status: "pending",
                lots_allotted: null,
                listing_price: null,
                listing_date: ipo.listing_date ?? null,
                notes: null,
            });

            await loadData(false);
            setSuccess(`${ipo.name} added to IPOs Applied.`);
        } catch (err) {
            console.error("Failed to apply to IPO:", err);
            setError(
                "Unable to add this application. It may already exist or the backend may have rejected it.",
            );
        }
    };


    /* ========================================================
       GMP OVAL
       ======================================================== */

    const renderGmp = (ipo: UpcomingIPO) => {
        const value = getGmpValue(ipo.gmp);

        let background = "#E5E7EB";
        let color = "#374151";

        if (value !== null && value > 0) {
            background = "#DCFCE7";
            color = "#166534";
        } else if (value !== null && value < 0) {
            background = "#FEE2E2";
            color = "#991B1B";
        }

        return (
            <Box
                component="span"
                sx={{
                    display: "inline-flex",
                    alignItems: "center",
                    justifyContent: "center",
                    minWidth: 62,
                    px: 1.5,
                    py: 0.5,
                    borderRadius: "999px",
                    backgroundColor: background,
                    color,
                    fontSize: "0.8rem",
                    fontWeight: 700,
                    whiteSpace: "nowrap",
                }}
            >
                {value === null
                    ? "—"
                    : `${value < 0 ? "−" : ""}₹${formatNumber(Math.abs(value))}`}
            </Box>
        );
    };


    /* ========================================================
       RENDER
       ======================================================== */

    return (
        <Box
            sx={{
                width: "100%",
                boxSizing: "border-box",
                p: { xs: 1.5, md: 3 },
            }}
        >
            {/* SUMMARY TILES */}

            <Box
                sx={{
                    display: "grid",
                    gridTemplateColumns: {
                        xs: "1fr",
                        sm: "repeat(2, minmax(0, 1fr))",
                        md: "repeat(3, minmax(0, 1fr))",
                        xl: "repeat(6, minmax(0, 1fr))",
                    },
                    gap: 2,
                    mb: 3,
                }}
            >
                <SummaryTile
                    title="Upcoming IPOs"
                    value={formatNumber(ipos.length)}
                    subtitle="Available IPO records"
                    accent="#2563EB"
                />

                <SummaryTile
                    title="Open Now"
                    value={formatNumber(openCount)}
                    subtitle="Currently open"
                    accent="#16A34A"
                />

                <SummaryTile
                    title="IPOs Applied"
                    value={formatNumber(applications.length)}
                    subtitle="Your applications"
                    accent="#7C3AED"
                />

                <SummaryTile
                    title="Allotted"
                    value={formatNumber(allottedApplications.length)}
                    subtitle="Applications allotted"
                    accent="#0D9488"
                />

                <SummaryTile
                    title="Total Invested"
                    value={formatCurrency(totalInvested)}
                    subtitle="Application amount"
                    accent="#D97706"
                />

                <SummaryTile
                    title="Profit / Loss"
                    value={formatCurrency(totalProfitLoss)}
                    subtitle="Known listing P/L"
                    accent={totalProfitLoss >= 0 ? "#16A34A" : "#DC2626"}
                />
            </Box>


            {/* MESSAGES */}

            {error && (
                <Alert
                    severity="error"
                    sx={{ mb: 2 }}
                    onClose={() => setError("")}
                >
                    {error}
                </Alert>
            )}

            {success && (
                <Alert
                    severity="success"
                    sx={{ mb: 2 }}
                    onClose={() => setSuccess("")}
                >
                    {success}
                </Alert>
            )}


            {/* INTERNAL IPO PAGE TABS */}

            <Paper
                elevation={1}
                sx={{
                    borderRadius: 2,
                    mb: 2,
                    px: 1,
                }}
            >
                <Tabs
                    value={activeTab}
                    onChange={(_, value: PageTab) => setActiveTab(value)}
                    variant="scrollable"
                    allowScrollButtonsMobile
                >
                    <Tab
                        label="Upcoming IPOs"
                        value="upcoming"
                    />
                    <Tab
                        label={`IPOs Applied (${applications.length})`}
                        value="applied"
                    />
                    <Tab
                        label={`Watchlist (${watchlist.length})`}
                        value="watchlist"
                    />
                </Tabs>
            </Paper>


            {loading ? (
                <Box
                    sx={{
                        minHeight: 250,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        gap: 2,
                    }}
                >
                    <CircularProgress size={28} />
                    <Typography color="text.secondary">
                        Loading IPO data...
                    </Typography>
                </Box>
            ) : (
                <>
                    {/* ====================================================
                       UPCOMING IPOs
                       ==================================================== */}

                    {activeTab === "upcoming" && (
                        <Box
                            sx={{
                                display: "grid",
                                gridTemplateColumns: {
                                    xs: "1fr",
                                    lg: "minmax(0, 3fr) minmax(280px, 1fr)",
                                },
                                gap: 2,
                                alignItems: "start",
                            }}
                        >
                            {/* UPCOMING IPO TABLE */}

                            <Paper
                                elevation={1}
                                sx={{
                                    minWidth: 0,
                                    borderRadius: 2,
                                    overflow: "hidden",
                                }}
                            >
                                <Box
                                    sx={{
                                        p: 2,
                                        display: "flex",
                                        flexWrap: "wrap",
                                        gap: 1.5,
                                        alignItems: "center",
                                        justifyContent: "space-between",
                                    }}
                                >
                                    <Box>
                                        <Typography variant="h6" fontWeight={700}>
                                            Upcoming IPOs
                                        </Typography>

                                        <Typography
                                            variant="body2"
                                            color="text.secondary"
                                        >
                                            Review IPO details and apply.
                                        </Typography>
                                    </Box>

                                    <Button
                                        variant="outlined"
                                        startIcon={
                                            refreshing ? (
                                                <CircularProgress size={16} />
                                            ) : (
                                                <RefreshIcon />
                                            )
                                        }
                                        onClick={handleRefresh}
                                        disabled={refreshing}
                                    >
                                        {refreshing ? "Refreshing..." : "Refresh"}
                                    </Button>
                                </Box>

                                <Divider />

                                <Box
                                    sx={{
                                        p: 2,
                                        display: "flex",
                                        flexWrap: "wrap",
                                        gap: 1.5,
                                    }}
                                >
                                    <TextField
                                        size="small"
                                        label="Search IPO"
                                        placeholder="Name or symbol"
                                        value={search}
                                        onChange={(event) =>
                                            setSearch(event.target.value)
                                        }
                                        sx={{
                                            flex: "1 1 200px",
                                            minWidth: 170,
                                        }}
                                    />

                                    <Select
                                        size="small"
                                        value={filter}
                                        onChange={(event) =>
                                            setFilter(event.target.value as IpoFilter)
                                        }
                                        sx={{ minWidth: 155 }}
                                    >
                                        <MenuItem value="all">All IPOs</MenuItem>
                                        <MenuItem value="mainboard">
                                            Mainboard
                                        </MenuItem>
                                        <MenuItem value="sme">SME / MSE</MenuItem>
                                    </Select>
                                </Box>

                                <TableContainer
                                    sx={{
                                        maxHeight: 620,
                                        overflowX: "auto",
                                    }}
                                >
                                    <Table
                                        stickyHeader
                                        size="small"
                                        sx={{ minWidth: 1320 }}
                                    >
                                        <TableHead>
                                            <TableRow>
                                                {[
                                                    "IPO Name",
                                                    "Type",
                                                    "Price Band (₹)",
                                                    "Lot Size",
                                                    "Money per Lot (₹)",
                                                    "Open Date",
                                                    "Close Date",
                                                    "GMP (₹)",
                                                    "Est. Listing Price (₹)",
                                                    "Status",
                                                    "Actions",
                                                ].map((heading) => (
                                                    <TableCell
                                                        key={heading}
                                                        sx={{
                                                            fontWeight: 700,
                                                            whiteSpace: "nowrap",
                                                            backgroundColor: "background.default",
                                                        }}
                                                    >
                                                        {heading}
                                                    </TableCell>
                                                ))}
                                            </TableRow>
                                        </TableHead>

                                        <TableBody>
                                            {filteredIpos.length === 0 ? (
                                                <TableRow>
                                                    <TableCell
                                                        colSpan={11}
                                                        align="center"
                                                        sx={{ py: 5 }}
                                                    >
                                                        <Typography color="text.secondary">
                                                            No IPOs match your filters.
                                                        </Typography>
                                                    </TableCell>
                                                </TableRow>
                                            ) : (
                                                filteredIpos.map((ipo) => {
                                                    const price =
                                                        ipo.price_max ??
                                                        ipo.price_min ??
                                                        null;

                                                    const gmp = getGmpValue(ipo.gmp);

                                                    const estimatedListingPrice =
                                                        price !== null && gmp !== null
                                                            ? price + gmp
                                                            : null;

                                                    const status = getIpoStatus(ipo);

                                                    const alreadyWatching =
                                                        isInWatchlist(ipo.id);

                                                    return (
                                                        <TableRow
                                                            hover
                                                            key={ipo.id}
                                                        >
                                                            <TableCell
                                                                sx={{
                                                                    minWidth: 180,
                                                                    maxWidth: 250,
                                                                }}
                                                            >
                                                                <Typography
                                                                    variant="body2"
                                                                    fontWeight={600}
                                                                >
                                                                    {ipo.name}
                                                                </Typography>

                                                                {ipo.symbol && (
                                                                    <Typography
                                                                        variant="caption"
                                                                        color="text.secondary"
                                                                    >
                                                                        {ipo.symbol}
                                                                    </Typography>
                                                                )}
                                                            </TableCell>

                                                            <TableCell>
                                                                {getBoard(ipo) ===
                                                                "mainboard"
                                                                    ? "Mainboard"
                                                                    : getBoard(ipo) ===
                                                                        "sme"
                                                                      ? "SME"
                                                                      : ipo.board ?? "—"}
                                                            </TableCell>

                                                            <TableCell
                                                                sx={{ whiteSpace: "nowrap" }}
                                                            >
                                                                {ipo.price_min != null &&
                                                                ipo.price_max != null
                                                                    ? ipo.price_min ===
                                                                      ipo.price_max
                                                                        ? formatNumber(
                                                                              ipo.price_min,
                                                                          )
                                                                        : `${formatNumber(
                                                                              ipo.price_min,
                                                                          )}–${formatNumber(
                                                                              ipo.price_max,
                                                                          )}`
                                                                    : "—"}
                                                            </TableCell>

                                                            <TableCell>
                                                                {formatNumber(ipo.lot_size)}
                                                            </TableCell>

                                                            <TableCell
                                                                sx={{ whiteSpace: "nowrap" }}
                                                            >
                                                                {ipo.lot_size &&
                                                                price !== null
                                                                    ? formatCurrency(
                                                                          ipo.lot_size *
                                                                              price,
                                                                      )
                                                                    : "—"}
                                                            </TableCell>

                                                            <TableCell
                                                                sx={{ whiteSpace: "nowrap" }}
                                                            >
                                                                {formatDate(ipo.open_date)}
                                                            </TableCell>

                                                            <TableCell
                                                                sx={{ whiteSpace: "nowrap" }}
                                                            >
                                                                {formatDate(ipo.close_date)}
                                                            </TableCell>

                                                            <TableCell>
                                                                {renderGmp(ipo)}
                                                            </TableCell>

                                                            <TableCell
                                                                sx={{ whiteSpace: "nowrap" }}
                                                            >
                                                                {estimatedListingPrice ===
                                                                null
                                                                    ? "—"
                                                                    : formatCurrency(
                                                                          estimatedListingPrice,
                                                                      )}
                                                            </TableCell>

                                                            <TableCell>
                                                                <Chip
                                                                    size="small"
                                                                    label={status}
                                                                    color={getStatusColor(
                                                                        status,
                                                                    )}
                                                                />
                                                            </TableCell>

                                                            <TableCell>
                                                                <Stack
                                                                    direction="row"
                                                                    spacing={0.5}
                                                                    alignItems="center"
                                                                >
                                                                    <Button
                                                                        size="small"
                                                                        variant="contained"
                                                                        onClick={() =>
                                                                            void applyToIpo(
                                                                                ipo,
                                                                            )
                                                                        }
                                                                        disabled={
                                                                            status ===
                                                                                "Closed" ||
                                                                            status ===
                                                                                "Listed" ||
                                                                            status ===
                                                                                "Withdrawn"
                                                                        }
                                                                    >
                                                                        Apply
                                                                    </Button>

                                                                    <Tooltip
                                                                        title={
                                                                            alreadyWatching
                                                                                ? "Remove from Watchlist"
                                                                                : "Add to Watchlist"
                                                                        }
                                                                    >
                                                                        <IconButton
                                                                            size="small"
                                                                            color={
                                                                                alreadyWatching
                                                                                    ? "primary"
                                                                                    : "default"
                                                                            }
                                                                            onClick={() =>
                                                                                alreadyWatching
                                                                                    ? removeFromWatchlist(
                                                                                          ipo.id,
                                                                                      )
                                                                                    : addToWatchlist(
                                                                                          ipo,
                                                                                      )
                                                                            }
                                                                        >
                                                                            {alreadyWatching ? (
                                                                                <BookmarkRemoveOutlinedIcon fontSize="small" />
                                                                            ) : (
                                                                                <BookmarkAddOutlinedIcon fontSize="small" />
                                                                            )}
                                                                        </IconButton>
                                                                    </Tooltip>
                                                                </Stack>
                                                            </TableCell>
                                                        </TableRow>
                                                    );
                                                })
                                            )}
                                        </TableBody>
                                    </Table>
                                </TableContainer>

                                <Box sx={{ p: 1.5 }}>
                                    <Typography
                                        variant="caption"
                                        color="text.secondary"
                                    >
                                        Showing {filteredIpos.length} of {ipos.length} IPOs.
                                        GMP is unofficial; estimated listing prices are indicative only.
                                    </Typography>
                                </Box>
                            </Paper>


                            {/* NOTES NOTEPAD - BESIDE TABLE */}

                            <Paper
                                elevation={1}
                                sx={{
                                    minWidth: 0,
                                    borderRadius: 2,
                                    overflow: "hidden",
                                }}
                            >
                                <Box
                                    sx={{
                                        p: 2,
                                        display: "flex",
                                        alignItems: "center",
                                        gap: 1,
                                    }}
                                >
                                    <NoteAltOutlinedIcon color="primary" />

                                    <Box sx={{ flex: 1 }}>
                                        <Typography variant="h6" fontWeight={700}>
                                            My IPO Notes
                                        </Typography>

                                        <Typography
                                            variant="caption"
                                            color="text.secondary"
                                        >
                                            Personal reminders and research
                                        </Typography>
                                    </Box>
                                </Box>

                                <Divider />

                                <Box sx={{ p: 2 }}>
                                    <TextField
                                        multiline
                                        minRows={14}
                                        maxRows={24}
                                        fullWidth
                                        placeholder={
                                            "Write your IPO notes here...\n\n• Important dates\n• IPO research\n• Application reminders"
                                        }
                                        value={notesDraft}
                                        onChange={(event) => {
                                            setNotesDraft(event.target.value);
                                            setNotesSaved(false);
                                        }}
                                        sx={{
                                            "& .MuiOutlinedInput-root": {
                                                alignItems: "flex-start",
                                                fontSize: "0.9rem",
                                                lineHeight: 1.7,
                                                backgroundColor: "background.default",
                                            },
                                        }}
                                    />

                                    <Button
                                        fullWidth
                                        sx={{ mt: 1.5 }}
                                        variant="contained"
                                        startIcon={<SaveOutlinedIcon />}
                                        onClick={saveNotes}
                                    >
                                        Save Notes
                                    </Button>

                                    <Typography
                                        variant="caption"
                                        color="text.secondary"
                                        sx={{ display: "block", mt: 1 }}
                                    >
                                        {notesSaved && notes.savedAt
                                            ? `Last saved ${new Date(
                                                  notes.savedAt,
                                              ).toLocaleString("en-IN")}`
                                            : notesSaved
                                              ? "Your notes are saved in this browser."
                                              : "Unsaved changes"}
                                    </Typography>
                                </Box>
                            </Paper>
                        </Box>
                    )}


                    {/* ====================================================
                       IPOs APPLIED
                       ==================================================== */}

                    {activeTab === "applied" && (
                        <Paper
                            elevation={1}
                            sx={{
                                borderRadius: 2,
                                overflow: "hidden",
                                minWidth: 0,
                            }}
                        >
                            <Box
                                sx={{
                                    p: 2,
                                    display: "flex",
                                    flexWrap: "wrap",
                                    alignItems: "center",
                                    gap: 1.5,
                                    justifyContent: "space-between",
                                }}
                            >
                                <Box>
                                    <Typography variant="h6" fontWeight={700}>
                                        IPOs Applied
                                    </Typography>

                                    <Typography
                                        variant="body2"
                                        color="text.secondary"
                                    >
                                        Manage applications and allotment outcomes.
                                    </Typography>
                                </Box>

                                <Stack
                                    direction={{ xs: "column", sm: "row" }}
                                    spacing={1}
                                    sx={{ width: { xs: "100%", sm: "auto" } }}
                                >
                                    <Button
                                        variant="contained"
                                        startIcon={<AddIcon />}
                                        onClick={() => openAddDialog()}
                                    >
                                        Add Application
                                    </Button>

                                    <Select
                                        size="small"
                                        displayEmpty
                                        value={selectedApplicationId}
                                        onChange={(event) =>
                                            setSelectedApplicationId(
                                                event.target.value,
                                            )
                                        }
                                        sx={{
                                            minWidth: { xs: "100%", sm: 220 },
                                        }}
                                    >
                                        <MenuItem value="">
                                            Select application to edit
                                        </MenuItem>

                                        {applications.map((application) => (
                                            <MenuItem
                                                key={application.id}
                                                value={application.id}
                                            >
                                                {application.ipo_name}
                                            </MenuItem>
                                        ))}
                                    </Select>

                                    <Button
                                        variant="outlined"
                                        startIcon={<EditIcon />}
                                        disabled={!selectedApplicationId}
                                        onClick={openEditDialog}
                                    >
                                        Edit Selected
                                    </Button>
                                </Stack>
                            </Box>

                            <Divider />

                            <TableContainer sx={{ overflowX: "auto" }}>
                                <Table
                                    size="small"
                                    sx={{ minWidth: 1450 }}
                                >
                                    <TableHead>
                                        <TableRow>
                                            {[
                                                "IPO Name",
                                                "Applied On",
                                                "Lots Applied",
                                                "Lot Size",
                                                "Shares",
                                                "Price / Share",
                                                "Application Amount",
                                                "Allotment Status",
                                                "Lots Allotted",
                                                "Listing Price",
                                                "Listing P/L",
                                                "Actions",
                                            ].map((heading) => (
                                                <TableCell
                                                    key={heading}
                                                    sx={{
                                                        fontWeight: 700,
                                                        whiteSpace: "nowrap",
                                                        backgroundColor: "background.default",
                                                    }}
                                                >
                                                    {heading}
                                                </TableCell>
                                            ))}
                                        </TableRow>
                                    </TableHead>

                                    <TableBody>
                                        {applications.length === 0 ? (
                                            <TableRow>
                                                <TableCell
                                                    colSpan={12}
                                                    align="center"
                                                    sx={{ py: 6 }}
                                                >
                                                    <Typography
                                                        color="text.secondary"
                                                        sx={{ mb: 2 }}
                                                    >
                                                        You haven't added any IPO applications yet.
                                                    </Typography>

                                                    <Button
                                                        variant="contained"
                                                        startIcon={<AddIcon />}
                                                        onClick={() =>
                                                            openAddDialog()
                                                        }
                                                    >
                                                        Add Your First Application
                                                    </Button>
                                                </TableCell>
                                            </TableRow>
                                        ) : (
                                            applications.map((application) => {
                                                const profitLoss =
                                                    getProfitLoss(application);

                                                return (
                                                    <TableRow
                                                        hover
                                                        key={application.id}
                                                        selected={
                                                            selectedApplicationId ===
                                                            application.id
                                                        }
                                                    >
                                                        <TableCell
                                                            sx={{
                                                                fontWeight: 600,
                                                                minWidth: 180,
                                                            }}
                                                        >
                                                            {application.ipo_name}
                                                        </TableCell>

                                                        <TableCell
                                                            sx={{ whiteSpace: "nowrap" }}
                                                        >
                                                            {formatDate(
                                                                application.applied_date,
                                                            )}
                                                        </TableCell>

                                                        <TableCell>
                                                            {formatNumber(
                                                                application.lots_applied,
                                                            )}
                                                        </TableCell>

                                                        <TableCell>
                                                            {formatNumber(
                                                                application.lot_size,
                                                            )}
                                                        </TableCell>

                                                        <TableCell>
                                                            {formatNumber(
                                                                getSharesApplied(
                                                                    application,
                                                                ),
                                                            )}
                                                        </TableCell>

                                                        <TableCell
                                                            sx={{ whiteSpace: "nowrap" }}
                                                        >
                                                            {formatCurrency(
                                                                application.price_per_share,
                                                            )}
                                                        </TableCell>

                                                        <TableCell
                                                            sx={{ whiteSpace: "nowrap" }}
                                                        >
                                                            {formatCurrency(
                                                                getApplicationAmount(
                                                                    application,
                                                                ),
                                                            )}
                                                        </TableCell>

                                                        <TableCell>
                                                            <Select
                                                                size="small"
                                                                value={
                                                                    application.allotment_status ===
                                                                    "allotted"
                                                                        ? "allotted"
                                                                        : application.allotment_status ===
                                                                            "not_allotted"
                                                                          ? "not_allotted"
                                                                          : "pending"
                                                                }
                                                                onChange={async (
                                                                    event,
                                                                ) => {
                                                                    const nextStatus =
                                                                        event.target
                                                                            .value as AllotmentStatus;

                                                                    try {
                                                                        await axios.put(
                                                                            `${API_BASE_URL}/api/ipos/applied/${application.id}`,
                                                                            {
                                                                                ...application,
                                                                                allotment_status:
                                                                                    nextStatus,
                                                                                notes:
                                                                                    application.notes ??
                                                                                    null,
                                                                            },
                                                                        );

                                                                        await loadData(
                                                                            false,
                                                                        );

                                                                        setSuccess(
                                                                            `Allotment status updated for ${application.ipo_name}.`,
                                                                        );

                                                                        setError("");
                                                                    } catch (err) {
                                                                        console.error(
                                                                            "Unable to update allotment status:",
                                                                            err,
                                                                        );

                                                                        setError(
                                                                            "Unable to update allotment status.",
                                                                        );
                                                                    }
                                                                }}
                                                                sx={{
                                                                    minWidth: 175,
                                                                    "& .MuiSelect-select": {
                                                                        py: 0.8,
                                                                    },
                                                                }}
                                                            >
                                                                <MenuItem value="pending">
                                                                    Allotment Pending
                                                                </MenuItem>

                                                                <MenuItem value="allotted">
                                                                    Allotted
                                                                </MenuItem>

                                                                <MenuItem value="not_allotted">
                                                                    Not Allotted
                                                                </MenuItem>
                                                            </Select>
                                                        </TableCell>

                                                        <TableCell>
                                                            {application.lots_allotted ??
                                                                "—"}
                                                        </TableCell>

                                                        <TableCell
                                                            sx={{ whiteSpace: "nowrap" }}
                                                        >
                                                            {application.listing_price !=
                                                            null
                                                                ? formatCurrency(
                                                                      application.listing_price,
                                                                  )
                                                                : "—"}
                                                        </TableCell>

                                                        <TableCell
                                                            sx={{
                                                                whiteSpace: "nowrap",
                                                                fontWeight: 600,
                                                                color:
                                                                    profitLoss == null
                                                                        ? "text.secondary"
                                                                        : profitLoss >= 0
                                                                          ? "success.main"
                                                                          : "error.main",
                                                            }}
                                                        >
                                                            {profitLoss == null
                                                                ? "—"
                                                                : formatCurrency(
                                                                      profitLoss,
                                                                  )}
                                                        </TableCell>

                                                        <TableCell>
                                                            <Stack
                                                                direction="row"
                                                                spacing={0.5}
                                                            >
                                                                <Tooltip title="Edit application">
                                                                    <IconButton
                                                                        size="small"
                                                                        onClick={() => {
                                                                            setSelectedApplicationId(
                                                                                application.id,
                                                                            );

                                                                            setEditingApplicationId(
                                                                                application.id,
                                                                            );

                                                                            setForm({
                                                                                ipo_id:
                                                                                    application.ipo_id,
                                                                                ipo_name:
                                                                                    application.ipo_name,
                                                                                applied_date:
                                                                                    application.applied_date ||
                                                                                    TODAY,
                                                                                lots_applied:
                                                                                    application.lots_applied,
                                                                                lot_size:
                                                                                    application.lot_size,
                                                                                price_per_share:
                                                                                    application.price_per_share,
                                                                                allotment_status:
                                                                                    application.allotment_status ===
                                                                                    "allotted"
                                                                                        ? "allotted"
                                                                                        : application.allotment_status ===
                                                                                            "not_allotted"
                                                                                          ? "not_allotted"
                                                                                          : "pending",
                                                                                lots_allotted:
                                                                                    application.lots_allotted ??
                                                                                    null,
                                                                                listing_price:
                                                                                    application.listing_price ??
                                                                                    null,
                                                                                listing_date:
                                                                                    application.listing_date ??
                                                                                    "",
                                                                                notes:
                                                                                    application.notes ??
                                                                                    "",
                                                                            });

                                                                            setDialogOpen(
                                                                                true,
                                                                            );
                                                                        }}
                                                                    >
                                                                        <EditIcon fontSize="small" />
                                                                    </IconButton>
                                                                </Tooltip>

                                                                <Tooltip title="Delete application">
                                                                    <IconButton
                                                                        size="small"
                                                                        color="error"
                                                                        onClick={() =>
                                                                            void deleteApplication(
                                                                                application,
                                                                            )
                                                                        }
                                                                    >
                                                                        <DeleteIcon fontSize="small" />
                                                                    </IconButton>
                                                                </Tooltip>
                                                            </Stack>
                                                        </TableCell>
                                                    </TableRow>
                                                );
                                            })
                                        )}
                                    </TableBody>
                                </Table>
                            </TableContainer>

                            <Box sx={{ p: 1.5 }}>
                                <Typography
                                    variant="caption"
                                    color="text.secondary"
                                >
                                    Allotment status starts as Allotment Pending. Update it when the official result is available.
                                </Typography>
                            </Box>
                        </Paper>
                    )}


                    {/* ====================================================
                       WATCHLIST - BELOW IPOs APPLIED TAB CONTENT
                       ==================================================== */}

                    {activeTab === "watchlist" && (
                        <Paper
                            elevation={1}
                            sx={{
                                borderRadius: 2,
                                overflow: "hidden",
                            }}
                        >
                            <Box
                                sx={{
                                    p: 2,
                                    display: "flex",
                                    flexWrap: "wrap",
                                    gap: 1,
                                    justifyContent: "space-between",
                                    alignItems: "center",
                                }}
                            >
                                <Box>
                                    <Typography variant="h6" fontWeight={700}>
                                        IPO Watchlist
                                    </Typography>

                                    <Typography
                                        variant="body2"
                                        color="text.secondary"
                                    >
                                        Keep track of IPOs you want to review later.
                                    </Typography>
                                </Box>

                                <Button
                                    variant="outlined"
                                    onClick={() => setActiveTab("upcoming")}
                                >
                                    Browse Upcoming IPOs
                                </Button>
                            </Box>

                            <Divider />

                            {watchlist.length === 0 ? (
                                <Box
                                    sx={{
                                        py: 8,
                                        px: 2,
                                        textAlign: "center",
                                    }}
                                >
                                    <BookmarkAddOutlinedIcon
                                        sx={{
                                            fontSize: 44,
                                            color: "text.secondary",
                                            mb: 1,
                                        }}
                                    />

                                    <Typography
                                        variant="h6"
                                        fontWeight={600}
                                        sx={{ mb: 1 }}
                                    >
                                        Your Watchlist is empty
                                    </Typography>

                                    <Typography
                                        color="text.secondary"
                                        sx={{ mb: 2 }}
                                    >
                                        Open Upcoming IPOs and click the bookmark icon
                                        beside an IPO to save it here.
                                    </Typography>

                                    <Button
                                        variant="contained"
                                        onClick={() => setActiveTab("upcoming")}
                                    >
                                        Explore IPOs
                                    </Button>
                                </Box>
                            ) : (
                                <TableContainer sx={{ overflowX: "auto" }}>
                                    <Table
                                        size="small"
                                        sx={{ minWidth: 900 }}
                                    >
                                        <TableHead>
                                            <TableRow>
                                                {[
                                                    "IPO Name",
                                                    "Type",
                                                    "Price Band (₹)",
                                                    "Lot Size",
                                                    "Open Date",
                                                    "Close Date",
                                                    "GMP (₹)",
                                                    "Status",
                                                    "Actions",
                                                ].map((heading) => (
                                                    <TableCell
                                                        key={heading}
                                                        sx={{
                                                            fontWeight: 700,
                                                            whiteSpace: "nowrap",
                                                            backgroundColor: "background.default",
                                                        }}
                                                    >
                                                        {heading}
                                                    </TableCell>
                                                ))}
                                            </TableRow>
                                        </TableHead>

                                        <TableBody>
                                            {watchlist.map((ipo) => {
                                                const status = getIpoStatus(ipo);

                                                return (
                                                    <TableRow
                                                        hover
                                                        key={ipo.id}
                                                    >
                                                        <TableCell
                                                            sx={{
                                                                fontWeight: 600,
                                                                minWidth: 180,
                                                            }}
                                                        >
                                                            {ipo.name}
                                                        </TableCell>

                                                        <TableCell>
                                                            {getBoard(ipo) ===
                                                            "mainboard"
                                                                ? "Mainboard"
                                                                : getBoard(ipo) ===
                                                                    "sme"
                                                                  ? "SME"
                                                                  : ipo.board ?? "—"}
                                                        </TableCell>

                                                        <TableCell
                                                            sx={{ whiteSpace: "nowrap" }}
                                                        >
                                                            {ipo.price_min != null &&
                                                            ipo.price_max != null
                                                                ? ipo.price_min ===
                                                                  ipo.price_max
                                                                    ? formatNumber(
                                                                          ipo.price_min,
                                                                      )
                                                                    : `${formatNumber(
                                                                          ipo.price_min,
                                                                      )}–${formatNumber(
                                                                          ipo.price_max,
                                                                      )}`
                                                                : "—"}
                                                        </TableCell>

                                                        <TableCell>
                                                            {formatNumber(ipo.lot_size)}
                                                        </TableCell>

                                                        <TableCell
                                                            sx={{ whiteSpace: "nowrap" }}
                                                        >
                                                            {formatDate(ipo.open_date)}
                                                        </TableCell>

                                                        <TableCell
                                                            sx={{ whiteSpace: "nowrap" }}
                                                        >
                                                            {formatDate(ipo.close_date)}
                                                        </TableCell>

                                                        <TableCell>
                                                            {renderGmp(ipo)}
                                                        </TableCell>

                                                        <TableCell>
                                                            <Chip
                                                                size="small"
                                                                label={status}
                                                                color={getStatusColor(
                                                                    status,
                                                                )}
                                                            />
                                                        </TableCell>

                                                        <TableCell>
                                                            <Stack
                                                                direction="row"
                                                                spacing={0.5}
                                                            >
                                                                <Button
                                                                    size="small"
                                                                    variant="outlined"
                                                                    onClick={() => {
                                                                        setActiveTab(
                                                                            "upcoming",
                                                                        );
                                                                        void applyToIpo(
                                                                            ipo,
                                                                        );
                                                                    }}
                                                                    disabled={
                                                                        status ===
                                                                            "Closed" ||
                                                                        status ===
                                                                            "Listed" ||
                                                                        status ===
                                                                            "Withdrawn"
                                                                    }
                                                                >
                                                                    Apply
                                                                </Button>

                                                                <Tooltip title="Remove from Watchlist">
                                                                    <IconButton
                                                                        size="small"
                                                                        color="error"
                                                                        onClick={() =>
                                                                            removeFromWatchlist(
                                                                                ipo.id,
                                                                            )
                                                                        }
                                                                    >
                                                                        <BookmarkRemoveOutlinedIcon fontSize="small" />
                                                                    </IconButton>
                                                                </Tooltip>
                                                            </Stack>
                                                        </TableCell>
                                                    </TableRow>
                                                );
                                            })}
                                        </TableBody>
                                    </Table>
                                </TableContainer>
                            )}
                        </Paper>
                    )}
                </>
            )}


            {/* ========================================================
               ADD / EDIT APPLICATION DIALOG
               ======================================================== */}

            <Dialog
                open={dialogOpen}
                onClose={closeDialog}
                fullWidth
                maxWidth="sm"
            >
                <DialogTitle>
                    {editingApplicationId
                        ? "Edit IPO Application"
                        : "Add IPO Application"}
                </DialogTitle>

                <DialogContent dividers>
                    <Stack spacing={2} sx={{ pt: 0.5 }}>
                        <TextField
                            select
                            fullWidth
                            label="Select IPO"
                            value={form.ipo_id}
                            onChange={(event) =>
                                handleFormChange(
                                    "ipo_id",
                                    event.target.value,
                                )
                            }
                        >
                            <MenuItem value="">
                                Enter an IPO manually
                            </MenuItem>

                            {ipos.map((ipo) => (
                                <MenuItem
                                    key={ipo.id}
                                    value={ipo.id}
                                >
                                    {ipo.name}
                                </MenuItem>
                            ))}
                        </TextField>

                        <TextField
                            fullWidth
                            label="IPO Name"
                            value={form.ipo_name}
                            onChange={(event) =>
                                handleFormChange(
                                    "ipo_name",
                                    event.target.value,
                                )
                            }
                            required
                        />

                        <TextField
                            fullWidth
                            type="date"
                            label="Applied Date"
                            value={form.applied_date}
                            onChange={(event) =>
                                handleFormChange(
                                    "applied_date",
                                    event.target.value,
                                )
                            }
                            slotProps={{
                                inputLabel: { shrink: true },
                            }}
                        />

                        <Box
                            sx={{
                                display: "grid",
                                gridTemplateColumns: {
                                    xs: "1fr",
                                    sm: "1fr 1fr",
                                },
                                gap: 2,
                            }}
                        >
                            <TextField
                                fullWidth
                                type="number"
                                label="Lots Applied"
                                value={form.lots_applied}
                                onChange={(event) =>
                                    handleFormChange(
                                        "lots_applied",
                                        Number(event.target.value),
                                    )
                                }
                                inputProps={{ min: 1 }}
                                required
                            />

                            <TextField
                                fullWidth
                                type="number"
                                label="Lot Size"
                                value={form.lot_size}
                                onChange={(event) =>
                                    handleFormChange(
                                        "lot_size",
                                        Number(event.target.value),
                                    )
                                }
                                inputProps={{ min: 1 }}
                                required
                            />
                        </Box>

                        <TextField
                            fullWidth
                            type="number"
                            label="Price per Share (₹)"
                            value={form.price_per_share}
                            onChange={(event) =>
                                handleFormChange(
                                    "price_per_share",
                                    Number(event.target.value),
                                )
                            }
                            inputProps={{ min: 0, step: 0.01 }}
                            required
                        />

                        <Paper
                            variant="outlined"
                            sx={{ p: 2, borderRadius: 2 }}
                        >
                            <Typography
                                variant="body2"
                                color="text.secondary"
                                sx={{ mb: 0.5 }}
                            >
                                Estimated application amount
                            </Typography>

                            <Typography variant="h6" fontWeight={700}>
                                {formatCurrency(
                                    Number(form.lots_applied || 0) *
                                        Number(form.lot_size || 0) *
                                        Number(form.price_per_share || 0),
                                )}
                            </Typography>
                        </Paper>

                        <TextField
                            select
                            fullWidth
                            label="Allotment Status"
                            value={form.allotment_status}
                            onChange={(event) =>
                                handleFormChange(
                                    "allotment_status",
                                    event.target.value as AllotmentStatus,
                                )
                            }
                        >
                            <MenuItem value="pending">
                                Allotment Pending
                            </MenuItem>

                            <MenuItem value="allotted">
                                Allotted
                            </MenuItem>

                            <MenuItem value="not_allotted">
                                Not Allotted
                            </MenuItem>
                        </TextField>

                        {form.allotment_status === "allotted" && (
                            <TextField
                                fullWidth
                                type="number"
                                label="Lots Allotted"
                                value={form.lots_allotted ?? ""}
                                onChange={(event) =>
                                    handleFormChange(
                                        "lots_allotted",
                                        event.target.value === ""
                                            ? null
                                            : Number(event.target.value),
                                    )
                                }
                                inputProps={{ min: 0 }}
                            />
                        )}

                        <TextField
                            fullWidth
                            type="number"
                            label="Listing Price (₹)"
                            value={form.listing_price ?? ""}
                            onChange={(event) =>
                                handleFormChange(
                                    "listing_price",
                                    event.target.value === ""
                                        ? null
                                        : Number(event.target.value),
                                )
                            }
                            inputProps={{ min: 0, step: 0.01 }}
                        />

                        <TextField
                            fullWidth
                            type="date"
                            label="Listing Date"
                            value={form.listing_date}
                            onChange={(event) =>
                                handleFormChange(
                                    "listing_date",
                                    event.target.value,
                                )
                            }
                            slotProps={{
                                inputLabel: { shrink: true },
                            }}
                        />

                        <TextField
                            fullWidth
                            multiline
                            minRows={2}
                            label="Application Notes (optional)"
                            placeholder="Optional notes for this application"
                            value={form.notes}
                            onChange={(event) =>
                                handleFormChange(
                                    "notes",
                                    event.target.value,
                                )
                            }
                        />
                    </Stack>
                </DialogContent>

                <DialogActions sx={{ p: 2 }}>
                    <Button
                        onClick={closeDialog}
                        disabled={savingApplication}
                    >
                        Cancel
                    </Button>

                    <Button
                        variant="contained"
                        onClick={() => void saveApplication()}
                        disabled={savingApplication}
                    >
                        {savingApplication ? (
                            <CircularProgress size={20} color="inherit" />
                        ) : editingApplicationId ? (
                            "Save Changes"
                        ) : (
                            "Add Application"
                        )}
                    </Button>
                </DialogActions>
            </Dialog>
        </Box>
    );
};

export default IpoPage;