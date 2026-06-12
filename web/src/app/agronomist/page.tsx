import AgronomistDashboard from "@/components/AgronomistDashboard";
import { Leaf } from "@/components/Icons";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarSeparator,
  SidebarTrigger,
} from "@/components/ui/sidebar";
import RoleSidebarProfile from "@/components/role-sidebar-profile";
import { BarChart3, FlaskConical, Home, ScanSearch } from "lucide-react";

const navItems = [
  { href: "/", label: "Beranda", icon: Home },
  { href: "/supervisor", label: "Supervisor", icon: ScanSearch },
  { href: "/agronomist", label: "Agronomist", icon: FlaskConical },
  { href: "/manager", label: "Manager", icon: BarChart3 },
] as const;

export default function AgronomistPage() {
  return (
    <SidebarProvider defaultOpen>
      <Sidebar className="border-r border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)]">
        <SidebarHeader className="px-3 py-4">
          <div className="flex items-center gap-3 rounded-[12px] border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] px-3 py-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-[var(--radius-button)] bg-[#324994] bg-[image:var(--gradient-action-blue-gradient)] text-white">
              <Leaf className="h-4 w-4" />
            </div>
            <div>
              <p className="text-[var(--text-body-sm)] font-semibold text-[var(--color-graphite-black)]">Plant Disease AI</p>
              <p className="text-[var(--text-caption)] text-[var(--color-smoke-gray)]">Workspace Agronomist</p>
            </div>
          </div>
        </SidebarHeader>

        <SidebarSeparator />

        <SidebarContent className="px-2 py-2">
          <SidebarGroup>
            <SidebarGroupLabel>Navigasi</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {navItems.map((item) => (
                  <SidebarMenuItem key={item.href}>
                    <SidebarMenuButton href={item.href} isActive={item.href === "/agronomist"}>
                        <item.icon className="h-4 w-4" />
                        <span>{item.label}</span>
                      </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        </SidebarContent>

        <SidebarSeparator />

        <SidebarFooter className="p-3">
          <RoleSidebarProfile
            name="Agronomist"
            email="agronomist@plantai.local"
            initials="AG"
            avatarClassName="bg-[#324994] bg-[image:var(--gradient-action-blue-gradient)]"
          />
        </SidebarFooter>

        <SidebarRail />
      </Sidebar>

      <SidebarInset className="min-h-screen bg-[var(--color-canvas-pale)] text-[var(--color-graphite-black)] overflow-hidden">
        <div className="border-b border-[var(--color-cloud-mist)] bg-[rgb(255_255_255_/_0.92)] px-4 py-3 backdrop-blur md:hidden">
          <div className="flex items-center gap-2">
            <SidebarTrigger />
            <p className="text-[var(--text-body-sm)] font-semibold">Workspace Agronomist</p>
          </div>
        </div>

        <main className="mx-auto flex w-full max-w-[1400px] flex-col gap-8 px-6 py-10">
          <section className="rounded-[var(--radius-card)] bg-[var(--color-canvas-white)] p-6 shadow-[var(--shadow-sm)]">
            <p className="text-[var(--text-caption)] uppercase tracking-[0.6px] text-[var(--color-smoke-gray)]">
              Labeling Console
            </p>
            <h1 className="mt-2 text-[var(--text-heading)] font-semibold leading-[var(--leading-heading)] tracking-[var(--tracking-heading)]">
              Peninjauan &amp; Pelabelan Tanaman
            </h1>
            <p className="mt-2 max-w-5xl text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">
              Agronomist bertugas melakukan verifikasi hasil, menentukan label final penyakit, dan
              memberikan catatan evaluasi untuk menjaga kualitas data training model.
            </p>
          </section>

          <AgronomistDashboard />
        </main>
      </SidebarInset>
    </SidebarProvider>
  );
}
