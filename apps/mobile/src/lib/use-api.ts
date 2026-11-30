import useSWR, { type SWRConfiguration } from "swr";

import { ApiError, get } from "./api";

/** SWR around the cached GET: `offline` is true when the data came from the phone's cache. */
export function useApi<T>(path: string | null, config?: SWRConfiguration) {
  const swr = useSWR(path, (p: string) => get<T>(p), { revalidateOnFocus: false, shouldRetryOnError: false, ...config });
  return {
    data: swr.data?.data,
    offline: swr.data?.offline ?? false,
    error: swr.error as ApiError | undefined,
    isLoading: swr.isLoading,
    mutate: swr.mutate,
  };
}
