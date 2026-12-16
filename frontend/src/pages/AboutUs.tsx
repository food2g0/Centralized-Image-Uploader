import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  BuildingIcon,
  CalendarIcon,
  ImageIcon,
  ShieldIcon,
  StackIcon,
  UsersIcon,
} from "../components/icons";

const FEATURES = [
  {
    icon: ImageIcon,
    title: "Centralized Image Storage",
    description: "Every branch's transaction images land in one organized, searchable place instead of scattered local folders.",
  },
  {
    icon: StackIcon,
    title: "Built for Record Keeping",
    description: "Images are tagged with branch, transaction type, and date automatically, so records stay organized for later retrieval.",
  },
  {
    icon: ShieldIcon,
    title: "Audit-Ready",
    description: "Every upload and change is logged, so compliance reviews and audits have a clear, traceable history.",
  },
  {
    icon: UsersIcon,
    title: "Role-Based Access",
    description: "Branch, admin, head office, and super admin accounts each see exactly what they're meant to - nothing more.",
  },
];

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  visible: { opacity: 1, y: 0 },
};

export function AboutUs() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 overflow-hidden">
      {/* Ambient animated background blobs */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <motion.div
          className="absolute -top-32 -left-32 w-[28rem] h-[28rem] rounded-full bg-red-200/30 blur-3xl"
          animate={{ x: [0, 40, 0], y: [0, 30, 0] }}
          transition={{ duration: 18, repeat: Infinity, ease: "easeInOut" }}
        />
        <motion.div
          className="absolute top-1/3 -right-40 w-[32rem] h-[32rem] rounded-full bg-[#001427]/10 blur-3xl"
          animate={{ x: [0, -30, 0], y: [0, 40, 0] }}
          transition={{ duration: 22, repeat: Infinity, ease: "easeInOut" }}
        />
      </div>

      {/* Nav */}
      <nav className="relative flex items-center justify-between px-6 lg:px-16 py-6">
        <div className="flex items-center gap-3">
          <img src="/rms-logo.png" alt="RMS" className="w-10 h-10 rounded-xl shadow-sm" />
          <span className="font-semibold text-slate-900">Record Management System</span>
        </div>
        <button
          onClick={() => navigate(-1)}
          className="text-sm font-semibold text-slate-600 hover:text-red-600 transition-colors"
        >
          Back
        </button>
      </nav>

      {/* Hero */}
      <section className="relative px-6 lg:px-16 pt-14 pb-20 text-center max-w-3xl mx-auto">
        <motion.p
          initial="hidden"
          animate="visible"
          variants={fadeUp}
          transition={{ duration: 0.5 }}
          className="inline-flex items-center gap-2 text-xs font-semibold tracking-wide text-red-600 bg-red-50 px-3 py-1.5 rounded-full mb-5"
        >
          <BuildingIcon className="w-3.5 h-3.5" />
          ABOUT THE SYSTEM
        </motion.p>
        <motion.h1
          initial="hidden"
          animate="visible"
          variants={fadeUp}
          transition={{ duration: 0.5, delay: 0.1 }}
          className="text-4xl lg:text-5xl font-bold leading-tight text-slate-900"
        >
          A centralized image uploader
          <br />
          for record keeping and management.
        </motion.h1>
        <motion.p
          initial="hidden"
          animate="visible"
          variants={fadeUp}
          transition={{ duration: 0.5, delay: 0.2 }}
          className="mt-5 text-slate-500 text-base leading-relaxed"
        >
          RMS exists to give every branch and corporation one shared source of truth for
          transaction records - replacing scattered local files with a single, organized, and
          auditable system.
        </motion.p>
      </section>

      {/* Features */}
      <section className="relative px-6 lg:px-16 pb-20 max-w-5xl mx-auto">
        <div className="grid sm:grid-cols-2 gap-5">
          {FEATURES.map((feature, i) => (
            <motion.div
              key={feature.title}
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: "-60px" }}
              transition={{ duration: 0.4, delay: i * 0.08 }}
              className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all"
            >
              <div className="w-10 h-10 rounded-xl bg-red-50 text-red-600 flex items-center justify-center mb-4">
                <feature.icon className="w-5 h-5" />
              </div>
              <h3 className="font-semibold text-slate-900 mb-1.5">{feature.title}</h3>
              <p className="text-sm text-slate-500 leading-relaxed">{feature.description}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* Published */}
      <section className="relative px-6 lg:px-16 pb-20 max-w-3xl mx-auto">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: "-60px" }}
          transition={{ duration: 0.4 }}
          className="flex items-center gap-4 bg-[#001427] text-white rounded-2xl p-6"
        >
          <div className="w-11 h-11 rounded-xl bg-white/10 flex items-center justify-center shrink-0">
            <CalendarIcon className="w-5 h-5" />
          </div>
          <div>
            <p className="text-xs text-slate-400 uppercase tracking-wide font-semibold">Published</p>
            <p className="text-lg font-semibold">August 2025</p>
          </div>
        </motion.div>
      </section>

      {/* Developer credit */}
      <section className="relative px-6 lg:px-16 pb-24 max-w-3xl mx-auto">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: "-60px" }}
          transition={{ duration: 0.4 }}
          className="text-center border-t border-slate-200 pt-10"
        >
          <p className="text-xs text-slate-400 uppercase tracking-wide font-semibold mb-4">Developed By</p>
          <p className="text-xl font-bold text-slate-900">Paolo B. Somido</p>
          <p className="text-sm text-slate-500">Full-Stack Developer</p>
        </motion.div>
      </section>

      <footer className="relative text-center text-xs text-slate-400 pb-10">
        &copy; {new Date().getFullYear()} Record Management System
      </footer>
    </div>
  );
}
