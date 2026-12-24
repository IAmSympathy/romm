import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { detailedRomFixture } from "@/utils/rom.fixtures";
import MissingMediaSlots from "./MissingMediaSlots.vue";

const { fetchMedia, refetchRom, snackbar } = vi.hoisted(() => ({
  fetchMedia: vi.fn(),
  refetchRom: vi.fn(),
  snackbar: { success: vi.fn(), warning: vi.fn(), error: vi.fn() },
}));

vi.mock("vue-i18n");
vi.mock("@/services/api/rom", () => ({ default: { fetchMedia } }));
vi.mock("@/composables/useRomSync", () => ({
  useRomSync: () => ({ refetchRom }),
}));
vi.mock("@/composables/useSnackbar", () => ({ useSnackbar: () => snackbar }));

function mountSlots() {
  return mount(MissingMediaSlots, {
    props: {
      rom: detailedRomFixture({ id: 5 }),
      items: [
        { type: "fanart", label: "Fan art", isVideo: false },
        { type: "video", label: "Video", isVideo: true },
      ],
    },
  });
}

describe("MissingMediaSlots", () => {
  beforeEach(() => vi.resetAllMocks());

  it("downloads only the type of the pressed slot, then reloads the game", async () => {
    const wrapper = mountSlots();
    const buttons = wrapper.findAll("button");
    expect(buttons).toHaveLength(2);

    await buttons[0]!.trigger("click");
    await flushPromises();

    expect(fetchMedia).toHaveBeenCalledExactlyOnceWith({
      romId: 5,
      mediaType: "fanart",
    });
    expect(refetchRom).toHaveBeenCalledWith(5);
    expect(snackbar.success).toHaveBeenCalledOnce();
  });

  it("says when no provider has it, apart from other failures", async () => {
    const wrapper = mountSlots();
    const button = wrapper.findAll("button")[0]!;

    fetchMedia.mockRejectedValueOnce({
      isAxiosError: true,
      response: { status: 404 },
    });
    await button.trigger("click");
    await flushPromises();
    expect(snackbar.warning).toHaveBeenCalledOnce();
    expect(snackbar.error).not.toHaveBeenCalled();

    fetchMedia.mockRejectedValueOnce(new Error("offline"));
    await button.trigger("click");
    await flushPromises();
    expect(snackbar.error).toHaveBeenCalledOnce();
    expect(refetchRom).not.toHaveBeenCalled();
  });
});
