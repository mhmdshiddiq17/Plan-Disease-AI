import { ChevronsUpDown } from "lucide-react";
import { SidebarMenu, SidebarMenuButton, SidebarMenuItem } from "@/components/ui/sidebar";

type RoleSidebarProfileProps = {
  name: string;
  email: string;
  initials: string;
  avatarClassName?: string;
};

export default function RoleSidebarProfile({
  name,
  email,
  initials,
  avatarClassName,
}: RoleSidebarProfileProps) {
  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <SidebarMenuButton
          size="lg"
          className="h-auto gap-3 rounded-[12px] border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] px-2.5 py-2.5 hover:bg-[var(--color-surface-frost)]"
        >
          <div
            className={[
              "flex h-10 w-10 items-center justify-center rounded-full text-[var(--text-body-sm)] font-semibold text-white",
              avatarClassName ?? "bg-[var(--color-action-red)]",
            ].join(" ")}
          >
            {initials}
          </div>
          <div className="grid flex-1 text-left leading-tight">
            <span className="truncate text-[var(--text-body)] font-semibold text-[var(--color-graphite-black)]">
              {name}
            </span>
            <span className="truncate text-[var(--text-body-sm)] text-[var(--color-smoke-gray)]">
              {email}
            </span>
          </div>
          <ChevronsUpDown className="ml-2 h-4 w-4 text-[var(--color-smoke-gray)]" />
        </SidebarMenuButton>
      </SidebarMenuItem>
    </SidebarMenu>
  );
}
