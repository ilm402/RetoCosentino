"use client"

import Image from "next/image"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Clock, LayoutList, Search, BookOpen, BarChart3 } from "lucide-react"
import { useEffect, useState } from "react"
import { cn } from "@/lib/utils"

export function Header() {
  const [currentTime, setCurrentTime] = useState<string>("")
  const [currentDate, setCurrentDate] = useState<string>("")
  const pathname = usePathname()

  useEffect(() => {
    const updateTime = () => {
      const now = new Date()
      setCurrentTime(
        now.toLocaleTimeString("es-ES", {
          hour: "2-digit",
          minute: "2-digit",
        })
      )
      setCurrentDate(
        now.toLocaleDateString("es-ES", {
          weekday: "long",
          day: "numeric",
          month: "long",
          year: "numeric",
        })
      )
    }

    updateTime()
    const interval = setInterval(updateTime, 1000)
    return () => clearInterval(interval)
  }, [])

  const navItems = [
    { href: "/", label: "Registro", icon: LayoutList },
    { href: "/buscador", label: "Buscador", icon: Search },
    { href: "/catalogo", label: "Catálogo", icon: BookOpen },
    { href: "/estadisticas", label: "Gráficas", icon: BarChart3 },
  ]

  return (
    <header className="bg-[#1a1a1a] text-white">
      <div className="container mx-auto px-4 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Link href="/">
              <Image
                src="https://hebbkx1anhila5yf.public.blob.vercel-storage.com/logocosentino-oL9nWVxJ1D1BZUfuDwU8qEnS5B60lF.webp"
                alt="Cosentino Logo"
                width={120}
                height={48}
                className="h-12 w-auto"
              />
            </Link>
            <div className="hidden md:block h-8 w-px bg-white/20" />
            <nav className="hidden md:flex items-center gap-1">
              {navItems.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors",
                    pathname === item.href
                      ? "bg-white/10 text-white"
                      : "text-white/70 hover:text-white hover:bg-white/5"
                  )}
                >
                  <item.icon className="h-4 w-4" />
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
          <div className="flex items-center gap-4">
            {/* Mobile nav */}
            <nav className="flex md:hidden items-center gap-1">
              {navItems.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "flex items-center gap-1 px-2 py-1.5 rounded-lg text-xs transition-colors",
                    pathname === item.href
                      ? "bg-white/10 text-white"
                      : "text-white/70 hover:text-white"
                  )}
                >
                  <item.icon className="h-3.5 w-3.5" />
                  {item.label}
                </Link>
              ))}
            </nav>
            <div className="flex items-center gap-2 text-sm text-white/70">
              <Clock className="h-4 w-4" />
              <span className="hidden sm:inline">{currentDate}</span>
              <span className="font-medium text-white">{currentTime}</span>
            </div>
          </div>
        </div>
      </div>
    </header>
  )
}
