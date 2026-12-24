<script setup lang="ts">
// ArtworkSubtab: the Media tab's Artwork panel, every art asset and video
// without a subtab of its own, each pinnable to the Overview tab, then an empty
// slot per missing type for those who can edit the game.
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import MediaShelf from "@/components/GameDetails/MediaShelf.vue";
import MissingMediaSlots from "@/components/GameDetails/MissingMediaSlots.vue";
import { useCan } from "@/composables/useCan";
import { usePinnedMedia } from "@/composables/usePinnedMedia";
import { REmptyState } from "@/lib";
import type { DetailedRom } from "@/stores/roms";
import { resolveMissingArtwork, resolveRomArtwork } from "@/utils/romArtwork";

const props = defineProps<{ rom: DetailedRom; suspended?: boolean }>();

const { t } = useI18n();
const { isPinned, togglePin } = usePinnedMedia(() => props.rom);

const canEdit = useCan("rom.edit");

const artwork = computed(() => resolveRomArtwork(props.rom));
const missing = computed(() =>
  canEdit.value ? resolveMissingArtwork(props.rom) : [],
);
</script>

<template>
  <div class="r-art">
    <REmptyState
      v-if="artwork.length === 0 && missing.length === 0"
      icon="mdi-image-off-outline"
      :title="t('rom.artwork-empty')"
    />

    <MediaShelf
      v-if="artwork.length > 0"
      :items="artwork"
      captions
      :suspended="suspended"
      :is-pinned="isPinned"
      @toggle-pin="togglePin"
    />

    <MissingMediaSlots v-if="missing.length > 0" :rom="rom" :items="missing" />
  </div>
</template>

<style scoped>
.r-art {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: var(--r-color-border-strong) transparent;
  padding-right: 4px;
}
</style>
