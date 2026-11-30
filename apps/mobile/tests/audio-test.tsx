import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { Alert } from "react-native";
import * as Speech from "expo-speech";

import { ListenButton } from "@/components/ui";

jest.mock("expo-router", () => ({ router: { push: jest.fn() } }));

const speech = Speech as jest.Mocked<typeof Speech>;

describe("pronunciation without a recording", () => {
  it("uses the phone's Arabic voice when one is installed", async () => {
    await render(<ListenButton text="كِتَاب" />);
    await fireEvent.press(screen.getByLabelText("শুনুন"));
    await waitFor(() => expect(speech.speak).toHaveBeenCalledWith("كِتَاب", expect.objectContaining({ voice: "ar-sa-x-arb-local" })));
  });

  it("explains in Bengali how to install an Arabic voice when the phone has none", async () => {
    speech.speak.mockClear();
    speech.getAvailableVoicesAsync.mockResolvedValue([{ identifier: "en-us", name: "en-us", language: "en-US", quality: "Default" } as never]);
    const alert = jest.spyOn(Alert, "alert").mockImplementation(() => undefined);
    // a fresh module so the voice found in the first test is not cached
    let Fresh: typeof ListenButton = ListenButton;
    jest.isolateModules(() => { Fresh = require("@/components/ui").ListenButton; });
    await render(<Fresh text="بَيْت" />);
    await fireEvent.press(screen.getByLabelText("শুনুন"));
    await waitFor(() => expect(alert).toHaveBeenCalledWith("আরবি কণ্ঠ ইনস্টল করা নেই", expect.any(String), expect.any(Array)));
    expect(speech.speak).not.toHaveBeenCalled();
  });
});
