"use client"

import * as React from "react"
import {
    Sidebar,
    SidebarContent,
    SidebarHeader,
    SidebarMenu,
    SidebarMenuButton,
    SidebarMenuItem,
    SidebarGroup,
    SidebarGroupLabel,
} from "@/components/ui/sidebar"
import { AdminSidebarItems } from "@/config/AdminSidebarItems"
import { usePathname } from "next/navigation"
import Link from "next/link"
import { Collapsible } from "@/components/ui/collapsible"
import { Bug } from "lucide-react"

export function AdminSidebar({ ...props }: React.ComponentProps<typeof Sidebar>) {
    const pathname = usePathname();

    return (
        <>
            <Sidebar variant="inset" className="bg-white/80 dark:bg-[#121212]/90 backdrop-blur-xl border-r border-fuchsia-100 dark:border-[#2a2a2a] shadow-xl shadow-fuchsia-100/50 dark:shadow-none" {...props}>
                <SidebarHeader className="border-b border-fuchsia-100 dark:border-[#2a2a2a] bg-gradient-to-r from-fuchsia-50 to-purple-50 dark:from-[#111] dark:to-[#1a1a1a] pb-4 pt-6">
                    <SidebarMenu>
                        <SidebarMenuItem>
                            <SidebarMenuButton size="lg" asChild className="hover:bg-transparent hover:scale-[1.02] transition-transform h-auto py-3">
                                <div className="flex flex-col flex-1 text-center justify-center items-center leading-tight gap-2">
                                    <div className="flex items-center justify-center gap-1.5">
                                        <span className="font-black text-[26px] text-transparent bg-clip-text bg-gradient-to-r from-fuchsia-600 to-purple-700 dark:from-[#22c55e] dark:to-[#4ade80] tracking-tight drop-shadow-sm">Markbug</span>
                                        <Bug className="w-[26px] h-[26px] mb-0.5 text-fuchsia-600 dark:text-[#22c55e] drop-shadow-sm" />
                                    </div>
                                    <span className="truncate text-[11.5px] font-bold text-fuchsia-600/90 dark:text-[#4ade80]/90 uppercase tracking-[0.18em]">Phân cụm AI Động</span>
                                </div>
                            </SidebarMenuButton>
                        </SidebarMenuItem>
                    </SidebarMenu>
                </SidebarHeader>
                <SidebarContent className="bg-gradient-to-b from-white to-fuchsia-50/30 dark:from-[#121212] dark:to-[#161616]">
                    <SidebarGroup>
                        <SidebarMenu className="space-y-2 px-3 mt-4">
                            {AdminSidebarItems.map((item) => {
                                const isActive = pathname === item.url;
                                return (
                                <Collapsible key={item.title} asChild>
                                    <SidebarMenuItem>
                                        <SidebarMenuButton asChild tooltip={item.title} className={`rounded-xl transition-all duration-300 font-bold py-6 px-4 hover:shadow-sm ${isActive ? 'bg-gradient-to-r from-fuchsia-500 to-purple-600 text-white shadow-lg shadow-fuchsia-500/30 scale-[1.02]' : 'text-slate-600 dark:text-[#22c55e] hover:bg-fuchsia-100/80 dark:hover:bg-[#222] hover:text-fuchsia-800 dark:text-[#4ade80]'}`}>
                                            <Link href={item.url} className="flex items-center gap-3">
                                                {React.cloneElement(item.icon as React.ReactElement, { className: `w-5 h-5 ${isActive ? 'text-white' : 'text-fuchsia-500 dark:text-[#4ade80]'}` })}
                                                <span className="text-[15px] tracking-wide">{item.title}</span>
                                            </Link>
                                        </SidebarMenuButton>
                                    </SidebarMenuItem>
                                </Collapsible>
                                )
                            })}
                        </SidebarMenu>
                    </SidebarGroup>
                </SidebarContent>
            </Sidebar>
        </>
    )
}
