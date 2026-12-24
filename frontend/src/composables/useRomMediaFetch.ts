// useRomMediaFetch: download one missing media type for a game, on request.
import axios from "axios";
import { reactive } from "vue";
import { useI18n } from "vue-i18n";
import type { MetadataMediaType } from "@/__generated__";
import { useRomSync } from "@/composables/useRomSync";
import { useSnackbar } from "@/composables/useSnackbar";
import romApi from "@/services/api/rom";
import type { DetailedRom } from "@/stores/roms";
import { errorMessage } from "@/utils/errorMessage";

export function useRomMediaFetch(rom: () => DetailedRom) {
  const { t } = useI18n();
  const snackbar = useSnackbar();
  const { refetchRom } = useRomSync();
  const fetching = reactive(new Set<MetadataMediaType>());

  async function fetchMedia(mediaType: MetadataMediaType, name: string) {
    if (fetching.has(mediaType)) return;
    const romId = rom().id;
    fetching.add(mediaType);
    try {
      await romApi.fetchMedia({ romId, mediaType });
      await refetchRom(romId);
      snackbar.success(t("rom.media-fetched", { name }), {
        icon: "mdi-check-bold",
      });
    } catch (error: unknown) {
      if (axios.isAxiosError(error) && error.response?.status === 404) {
        snackbar.warning(t("rom.media-not-found", { name }), {
          icon: "mdi-image-off-outline",
        });
      } else {
        snackbar.error(
          t("rom.media-fetch-failed", { name, error: errorMessage(error) }),
          { icon: "mdi-close-circle" },
        );
      }
    } finally {
      fetching.delete(mediaType);
    }
  }

  return { fetching, fetchMedia };
}
