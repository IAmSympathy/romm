import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { RDropzone } from "@/lib";
import { detailedRomFixture } from "@/utils/rom.fixtures";
import ManualSubtab from "./ManualSubtab.vue";

const { fetchMedia, canEdit } = vi.hoisted(() => ({
  fetchMedia: vi.fn(),
  canEdit: { value: false },
}));

vi.mock("vue-i18n");
vi.mock("@/services/api/rom", () => ({ default: { fetchMedia } }));
vi.mock("@/composables/useCan", () => ({ useCan: () => ref(canEdit.value) }));
vi.mock("@/composables/useRomSync", () => ({
  useRomSync: () => ({ refetchRom: vi.fn() }),
}));
vi.mock("@/composables/useSnackbar", () => ({
  useSnackbar: () => ({ success: vi.fn(), warning: vi.fn(), error: vi.fn() }),
}));

describe("ManualSubtab without a manual", () => {
  beforeEach(() => fetchMedia.mockReset());

  it.each([true, false])(
    "offers the download, and the upload only to editors (editor: %s)",
    async (editor) => {
      canEdit.value = editor;
      const wrapper = mount(ManualSubtab, {
        props: {
          rom: detailedRomFixture({
            id: 5,
            has_manual: false,
            path_manual: "",
            files: [],
          }),
        },
      });
      expect(wrapper.findComponent(RDropzone).exists()).toBe(editor);

      const button = wrapper
        .findAll("button")
        .find((b) => b.text().includes("common.download"));
      await button!.trigger("click");
      await flushPromises();

      expect(fetchMedia).toHaveBeenCalledExactlyOnceWith({
        romId: 5,
        mediaType: "manual",
      });
    },
  );
});
