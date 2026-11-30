import { render, screen, waitFor } from "@testing-library/react-native";
import { Text } from "react-native";

import * as api from "@/lib/api";
import { AuthProvider, useAuth } from "@/lib/auth";

jest.mock("@/lib/push", () => ({ unregisterPush: jest.fn(async () => undefined) }));

function Who() {
  const { user, loading } = useAuth();
  if (loading) return <Text>loading</Text>;
  return <Text testID="who">{user ? `${user.username}:${user.is_guest}` : "signed-out"}</Text>;
}

const guestSession = {
  access: "a", refresh: "r",
  user: { id: 7, username: "guest-abc", is_guest: true },
};

beforeEach(() => {
  jest.restoreAllMocks();
  jest.requireMock("expo-secure-store").__store.clear();
});

describe("guest start", () => {
  it("signs a new install in as a guest when the server allows it", async () => {
    const request = jest.spyOn(api, "request").mockResolvedValueOnce(guestSession as never);
    await render(<AuthProvider><Who /></AuthProvider>);
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("guest-abc:true"));
    expect(request).toHaveBeenCalledWith("auth/guest/", { method: "POST", auth: false });
    expect(await jest.requireMock("expo-secure-store").getItemAsync("ala.refresh")).toBe("r");
  });

  it("shows the sign-in screen when guest access is off", async () => {
    jest.spyOn(api, "request").mockRejectedValueOnce(new api.ApiError(404, null));
    await render(<AuthProvider><Who /></AuthProvider>);
    await waitFor(() => expect(screen.getByTestId("who")).toHaveTextContent("signed-out"));
  });
});
