import { BookOpenIcon, LayoutDashboardIcon, ChartNoAxesCombined, Home, BugIcon } from "lucide-react"
import { PATH } from "./path"

export const AdminSidebarItems = [

    {
        title: "Nhập dữ liệu",
        url: PATH.NHAP_DU_LIEU,
        icon: (
            <BookOpenIcon />
        ),
    },
    {
        title: "Kết quả",
        url: PATH.KET_QUA,
        icon: (
            <LayoutDashboardIcon />
        ),
    },
    {
        title: "Biểu đồ",
        url: PATH.BIEU_DO,
        icon: (
            <ChartNoAxesCombined />
        ),
    },
    {
        title: "Chatbot",
        url: PATH.CHATBOT,
        icon: (
            <BugIcon />
        ),
    },
]