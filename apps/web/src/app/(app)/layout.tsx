import { AppShell } from "@/components/app-shell";
import { UserProvider } from "@/components/providers";
import { VerifyBanner } from "@/components/verify-banner";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <UserProvider>
      <AppShell>
        <VerifyBanner />
        {children}
      </AppShell>
    </UserProvider>
  );
}
