"use client";

import { useState, useRef, useEffect } from "react";
import { Send, Sparkles, User, Bot, Paperclip, MoreHorizontal, Bug } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface Message {
    id: string;
    role: "user" | "assistant";
    content: string;
    timestamp: Date;
}

const ChatbotPage = () => {
    const [messages, setMessages] = useState<Message[]>([
        {
            id: "1",
            role: "assistant",
            content: "Chào bạn! Tôi là Markbug AI — trợ lý phân tích marketing thông minh. Hãy hỏi tôi về các cụm khách hàng, hoặc yêu cầu tôi sửa đổi bất cứ chiến lược nào!",
            timestamp: new Date(),
        },
    ]);
    const [input, setInput] = useState("");
    const [isTyping, setIsTyping] = useState(false);
    const scrollRef = useRef<HTMLDivElement>(null);
    const [sessionId, setSessionId] = useState<string | null>(null);
    const [isMounted, setIsMounted] = useState(false);

    // Load from localStorage on mount
    useEffect(() => {
        setIsMounted(true);
        const savedMessages = localStorage.getItem("markbug_chat_messages");
        const savedInput = localStorage.getItem("markbug_chat_input");
        const savedSession = localStorage.getItem("markbug_chat_session");
        
        if (savedMessages) {
            try {
                const parsed = JSON.parse(savedMessages);
                setMessages(parsed.map((m: any) => ({ ...m, timestamp: new Date(m.timestamp) })));
            } catch (e) {
                console.error("Failed to parse chat messages", e);
            }
        }
        if (savedInput) setInput(savedInput);
        if (savedSession) setSessionId(savedSession);
    }, []);

    // Save to localStorage when state changes
    useEffect(() => {
        if (!isMounted) return;
        localStorage.setItem("markbug_chat_messages", JSON.stringify(messages));
    }, [messages, isMounted]);

    useEffect(() => {
        if (!isMounted) return;
        localStorage.setItem("markbug_chat_input", input);
    }, [input, isMounted]);

    useEffect(() => {
        if (!isMounted || !sessionId) return;
        localStorage.setItem("markbug_chat_session", sessionId);
    }, [sessionId, isMounted]);

    // Auto-scroll to bottom
    useEffect(() => {
        if (scrollRef.current) {
            scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
        }
    }, [messages, isTyping]);

    const handleSend = async () => {
        if (!input.trim() || isTyping) return;

        const userMessage: Message = {
            id: Date.now().toString(),
            role: "user",
            content: input,
            timestamp: new Date(),
        };

        setMessages((prev) => [...prev, userMessage]);
        setInput("");
        setIsTyping(true);

        try {
            const res = await fetch("/api/chatbot", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ question: input, session_id: sessionId }),
            });

            const data = await res.json();

            if (data.session_id && !sessionId) setSessionId(data.session_id);

            const aiMessage: Message = {
                id: (Date.now() + 1).toString(),
                role: "assistant",
                content: data.answer || data.error || "Không nhận được phản hồi.",
                timestamp: new Date()
            };
            setMessages((prev) => [...prev, aiMessage]);
        } catch (err) {
            setMessages((prev) => [...prev, {
                id: (Date.now() + 1).toString(),
                role: "assistant",
                content: "Lỗi kết nối với hệ thống AI. Vui lòng thử lại.",
                timestamp: new Date(),
            }]);
        } finally {
            setIsTyping(false);
        }
    };

    return (
        <div className="flex flex-col h-[calc(100vh-140px)] w-full bg-gradient-to-br from-fuchsia-100/50 via-purple-100/50 to-indigo-100/50 dark:from-[#0a0a0a] dark:via-[#111111] dark:to-[#0a0a0a] backdrop-blur-3xl rounded-3xl border-4 border-white dark:border-[#2a2a2a] shadow-2xl shadow-indigo-200/50 dark:shadow-none overflow-hidden transition-all duration-500">
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-fuchsia-100 dark:border-[#2a2a2a] bg-white/70 dark:bg-[#121212]/80 backdrop-blur-md">
                <div className="flex items-center gap-3">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-fuchsia-400 to-purple-600 text-white shadow-lg shadow-fuchsia-500/30 dark:shadow-none animate-pulse">
                        <Bug className="size-6" />
                    </div>
                    <div>
                        <h2 className="text-lg font-black tracking-tight text-fuchsia-700 dark:text-[#4ade80]">Markbug AI</h2>
                        <div className="flex items-center gap-1.5 mt-0.5">
                            <div className="h-2 w-2 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.8)]" />
                            <span className="text-[10px] text-fuchsia-500 dark:text-[#22c55e] font-bold uppercase tracking-widest bg-fuchsia-50 dark:bg-[#1a1a1a] px-2 py-0.5 rounded-full border border-fuchsia-100 dark:border-[#2a2a2a]">Trực tuyến</span>
                        </div>
                    </div>
                </div>
                <Button 
                    variant="ghost" 
                    size="sm" 
                    className="rounded-xl text-fuchsia-600 dark:text-[#4ade80] hover:bg-fuchsia-100 dark:hover:bg-[#1a1a1a] border border-transparent hover:border-fuchsia-200 dark:hover:border-[#2a2a2a] transition-all font-semibold text-xs"
                    onClick={() => {
                        localStorage.removeItem("markbug_chat_messages");
                        localStorage.removeItem("markbug_chat_input");
                        localStorage.removeItem("markbug_chat_session");
                        setSessionId(null);
                        setMessages([{
                            id: Date.now().toString(),
                            role: "assistant",
                            content: "Chào bạn! Tôi là Markbug AI. Mọi lịch sử trò chuyện đã được xóa. Tôi có thể giúp gì cho bạn ngay lúc này?",
                            timestamp: new Date()
                        }]);
                    }}
                >
                    Xóa lịch sử trò chuyện
                </Button>
            </div>

            {/* Chat Area */}
            <div
                ref={scrollRef}
                className="flex-1 overflow-y-auto p-6 space-y-6 custom-scrollbar scroll-smooth"
            >
                {messages.map((msg) => (
                    <div
                        key={msg.id}
                        className={cn(
                            "flex gap-3 max-w-[85%] animate-in fade-in slide-in-from-bottom-2 duration-300",
                            msg.role === "user" ? "ml-auto flex-row-reverse" : "mr-auto"
                        )}
                    >
                        {/* Avatar */}
                        <div className={cn(
                            "flex h-10 w-10 shrink-0 select-none items-center justify-center rounded-2xl shadow-md",
                            msg.role === "assistant" ? "bg-gradient-to-br from-fuchsia-500 to-purple-600 text-white" : "bg-white dark:bg-[#1a1a1a] border-2 border-fuchsia-100 dark:border-[#2a2a2a] text-fuchsia-600 dark:text-[#4ade80]"
                        )}>
                            {msg.role === "assistant" ? <Bug className="size-5" /> : <User className="size-5" />}
                        </div>

                        {/* Content */}
                        <div className="flex flex-col gap-1.5">
                            <div className={cn(
                                "rounded-2xl px-5 py-4 text-[15px] shadow-sm leading-relaxed max-w-none break-words",
                                msg.role === "assistant"
                                    ? "bg-white/80 dark:bg-[#1a1a1a]/80 backdrop-blur-md border border-fuchsia-50 dark:border-[#2a2a2a] text-slate-800 dark:text-[#22c55e] border-tl-sm rounded-tl-sm"
                                    : "bg-gradient-to-r from-fuchsia-500 to-purple-600 text-white rounded-tr-sm shadow-md shadow-fuchsia-500/20"
                            )}>
                                <span className="whitespace-pre-wrap">{msg.content}</span>
                            </div>
                            <span className={cn(
                                "text-[11px] opacity-60 font-bold px-1 text-purple-800 dark:text-[#4ade80]",
                                msg.role === "user" ? "text-right" : "text-left"
                            )}>
                                {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                            </span>
                        </div>
                    </div>
                ))}

                {isTyping && (
                    <div className="flex gap-3 mr-auto animate-pulse pl-1">
                        <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-fuchsia-500 to-purple-600 text-white shadow-md">
                            <Bug className="size-5" />
                        </div>
                        <div className="bg-white/80 dark:bg-[#1a1a1a]/80 backdrop-blur-md border border-fuchsia-50 dark:border-[#2a2a2a] rounded-2xl rounded-tl-sm px-5 py-4 flex gap-1.5 items-center">
                            <div className="w-2 h-2 bg-fuchsia-400 dark:bg-[#22c55e] rounded-full animate-bounce" />
                            <div className="w-2 h-2 bg-fuchsia-400 dark:bg-[#22c55e] rounded-full animate-bounce [animation-delay:0.2s]" />
                            <div className="w-2 h-2 bg-fuchsia-400 dark:bg-[#22c55e] rounded-full animate-bounce [animation-delay:0.4s]" />
                        </div>
                    </div>
                )}
            </div>

            {/* Input Bar */}
            <div className="p-5 bg-white/60 dark:bg-[#121212]/80 backdrop-blur-xl border-t border-fuchsia-100 dark:border-[#2a2a2a]">
                <div className="relative group max-w-4xl mx-auto flex items-end gap-3">
                    <div className="flex-1 relative">
                        <textarea
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                            onKeyDown={(e) => {
                                if (e.key === "Enter" && !e.shiftKey) {
                                    e.preventDefault();
                                    handleSend();
                                }
                            }}
                            placeholder="Nhập yêu cầu phân tích dữ liệu hoặc chiến lược..."
                            className="w-full min-h-[56px] max-h-[200px] rounded-3xl border-2 border-fuchsia-100 dark:border-[#2a2a2a] bg-white/80 dark:bg-[#1a1a1a]/80 px-6 py-4 pr-12 text-[15px] font-medium text-slate-700 dark:text-[#22c55e] placeholder:text-slate-400 dark:placeholder:text-[#22c55e]/40 focus-visible:outline-none focus:ring-4 focus:ring-fuchsia-400/30 dark:focus:ring-emerald-500/20 focus:border-fuchsia-400 dark:focus:border-[#4ade80] transition-all resize-none shadow-inner"
                        />
                        <div className="absolute left-6 top-[-24px] opacity-0 group-focus-within:opacity-100 transition-opacity flex gap-2">
                            <span className="text-[10px] bg-gradient-to-r from-fuchsia-100 to-purple-100 dark:from-[#1a1a1a] dark:to-[#222] px-3 py-1 rounded-full border border-fuchsia-200 dark:border-[#333] text-fuchsia-700 dark:text-[#4ade80] font-bold uppercase tracking-widest shadow-sm">AI Mode: GPT-4o</span>
                        </div>
                    </div>
                    <Button
                        size="icon"
                        onClick={handleSend}
                        disabled={!input.trim() || isTyping}
                        className="h-[56px] w-[56px] rounded-2xl shrink-0 bg-gradient-to-br from-fuchsia-500 to-purple-600 hover:from-fuchsia-400 hover:to-purple-500 disabled:from-slate-200 disabled:to-slate-300 disabled:dark:from-[#2a2a2a] disabled:dark:to-[#333] shadow-xl shadow-fuchsia-500/40 disabled:shadow-none text-white active:scale-95 transition-all"
                    >
                        <Send className="size-6 ml-0.5" />
                    </Button>
                </div>
            </div>
        </div>
    );
};

export default ChatbotPage;