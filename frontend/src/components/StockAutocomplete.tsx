import { useEffect, useState } from "react";
import axios from "axios";
import {
    Autocomplete,
    Box,
    Chip,
    CircularProgress,
    TextField,
    Typography,
} from "@mui/material";

export interface StockSearchResult {
    symbol: string;
    base_symbol: string;
    company_name: string;
    exchange: string;
    isin?: string | null;
}

interface StockAutocompleteProps {
    label?: string;
    placeholder?: string;
    value: string;
    onChange: (symbol: string) => void;
    onSelectOption?: (option: StockSearchResult | null) => void;
    fullWidth?: boolean;
    size?: "small" | "medium";
}

const api = axios.create({
    baseURL: "http://127.0.0.1:8000",
});

export default function StockAutocomplete({
    label = "Stock Symbol",
    placeholder = "Search e.g. Tata Steel, BHEL, HFCL...",
    value,
    onChange,
    onSelectOption,
    fullWidth = true,
    size = "medium",
}: StockAutocompleteProps) {
    const [inputValue, setInputValue] = useState(value);
    const [options, setOptions] = useState<StockSearchResult[]>([]);
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        setInputValue(value);
    }, [value]);

    useEffect(() => {
        const query = inputValue.trim();
        if (query.length < 2) {
            setOptions([]);
            return;
        }

        const timer = setTimeout(async () => {
            setLoading(true);
            try {
                const res = await api.get("/stocks/search", {
                    params: { q: query, limit: 8 },
                });
                setOptions(res.data?.results ?? []);
            } catch {
                setOptions([]);
            } finally {
                setLoading(false);
            }
        }, 250);

        return () => clearTimeout(timer);
    }, [inputValue]);

    return (
        <Autocomplete<StockSearchResult, false, false, true>
            freeSolo
            fullWidth={fullWidth}
            size={size}
            options={options}
            filterOptions={(x) => x}
            loading={loading}
            inputValue={inputValue}
            onInputChange={(_, newInputValue, reason) => {
                setInputValue(newInputValue);
                if (reason === "input") {
                    onChange(newInputValue);
                }
            }}
            onChange={(_, newValue) => {
                if (typeof newValue === "string") {
                    const sym = newValue.trim().toUpperCase();
                    onChange(sym);
                    onSelectOption?.(null);
                } else if (newValue) {
                    onChange(newValue.symbol);
                    setInputValue(newValue.symbol);
                    onSelectOption?.(newValue);
                } else {
                    onChange("");
                    onSelectOption?.(null);
                }
            }}
            getOptionLabel={(option) =>
                typeof option === "string"
                    ? option
                    : `${option.base_symbol} — ${option.company_name}`
            }
            renderOption={(props, option) => {
                const { key, ...rest } = props;
                return (
                    <Box
                        component="li"
                        key={key}
                        {...rest}
                        sx={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            gap: 1.5,
                            width: "100%",
                        }}
                    >
                        <Box sx={{ minWidth: 0 }}>
                            <Typography variant="body2" fontWeight={700}>
                                {option.base_symbol}
                            </Typography>
                            <Typography
                                variant="caption"
                                color="text.secondary"
                                noWrap
                                display="block"
                            >
                                {option.company_name}
                            </Typography>
                        </Box>
                        <Chip
                            label={option.exchange}
                            size="small"
                            variant="outlined"
                        />
                    </Box>
                );
            }}
            renderInput={(params) => (
                <TextField
                    {...params}
                    label={label}
                    placeholder={placeholder}
                    slotProps={{
                        ...params.slotProps,
                        input: {
                            ...params.slotProps.input,
                            endAdornment: (
                                <>
                                    {loading ? (
                                        <CircularProgress color="inherit" size={18} />
                                    ) : null}
                                    {params.slotProps.input.endAdornment}
                                </>
                            ),
                        },
                    }}
                />
            )}
        />
    );
}
