<script setup lang="ts">
// MissingMediaSlots: one empty slot per media type the game has no file for,
// each with a button that looks it up and downloads it.
import { useI18n } from "vue-i18n";
import { useRomMediaFetch } from "@/composables/useRomMediaFetch";
import { RButton, RIcon } from "@/lib";
import type { DetailedRom } from "@/stores/roms";
import type { MissingArtwork } from "@/utils/romArtwork";

const props = defineProps<{ rom: DetailedRom; items: MissingArtwork[] }>();

const { t } = useI18n();
const { fetching, fetchMedia } = useRomMediaFetch(() => props.rom);
</script>

<template>
  <section class="r-media-slots" :aria-label="t('rom.media-missing')">
    <h3 class="r-media-slots__title">{{ t("rom.media-missing") }}</h3>
    <ul class="r-media-slots__grid">
      <li v-for="item in items" :key="item.type" class="r-media-slots__slot">
        <RIcon
          :icon="item.isVideo ? 'mdi-video-outline' : 'mdi-image-outline'"
          size="28"
        />
        <span class="r-media-slots__label">{{ item.label }}</span>
        <RButton
          variant="outlined"
          size="small"
          prepend-icon="mdi-cloud-download-outline"
          :aria-label="`${t('common.download')}: ${item.label}`"
          :loading="fetching.has(item.type)"
          :disabled="fetching.has(item.type)"
          @click="fetchMedia(item.type, item.label)"
        >
          {{ t("common.download") }}
        </RButton>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.r-media-slots {
  display: flex;
  flex-direction: column;
  gap: var(--r-space-3);
  padding: var(--r-space-3) 2px var(--r-space-2);
}

.r-media-slots__title {
  margin: 0;
  font-size: var(--r-font-size-md);
  font-weight: var(--r-font-weight-semibold);
  color: var(--r-color-fg);
}

.r-media-slots__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: var(--r-space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.r-media-slots__slot {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: space-between;
  gap: var(--r-space-2);
  padding: var(--r-space-4) var(--r-space-3);
  color: var(--r-color-fg-muted);
  text-align: center;
  background: var(--r-color-bg-elevated);
  border: 1px dashed var(--r-color-border);
  border-radius: var(--r-radius-md);
}

.r-media-slots__label {
  font-size: var(--r-font-size-sm);
}
</style>
