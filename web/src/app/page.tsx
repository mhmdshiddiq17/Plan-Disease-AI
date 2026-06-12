import { Leaf } from "@/components/Icons";
import Link from "next/link";

export default function Home() {
  return (
    <div className="min-h-screen bg-[var(--color-canvas-pale)] text-[var(--color-graphite-black)]">
      <header className="sticky top-0 z-20 border-b border-[var(--color-cloud-mist)] bg-[rgb(255_255_255_/_0.92)] backdrop-blur">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-[var(--radius-button)] bg-[var(--color-action-red)] text-white">
              <Leaf className="h-4 w-4" />
            </div>
            <div>
              <p className="text-[var(--text-body)] font-semibold">Plant Disease AI</p>
              <p className="text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                Dashboard Kawasan Sentra Produksi Pangan
              </p>
            </div>
          </div>
          <div className="hidden items-center gap-2 sm:flex">
            <Link
              href="/supervisor"
              className="rounded-[var(--radius-button)] bg-[#324994] bg-[image:var(--gradient-action-blue-gradient)] px-3 py-2 text-[var(--text-body-sm)] font-medium text-white transition hover:shadow-[var(--shadow-md)]"
            >
              Supervisor
            </Link>
            <Link
              href="/agronomist"
              className="rounded-[var(--radius-button)] bg-[var(--color-action-red)] px-3 py-2 text-[var(--text-body-sm)] font-medium text-white transition hover:shadow-[var(--shadow-md)]"
            >
              Agronomist
            </Link>
            <Link
              href="/manager"
              className="rounded-[var(--radius-button)] border border-[var(--color-graphite-black)] px-3 py-2 text-[var(--text-body-sm)] font-medium text-[var(--color-graphite-black)] transition hover:bg-[var(--color-canvas-white)]"
            >
              Manager
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-6xl flex-col gap-10 px-6 py-12">
        <section className="rounded-[var(--radius-large)] bg-[var(--color-canvas-white)] px-6 py-10 shadow-[var(--shadow-sm)] sm:px-10">
          <p className="text-[var(--text-caption)] uppercase tracking-[0.6px] text-[var(--color-smoke-gray)]">
            Dashboard Selection
          </p>
          <h1 className="mt-3 max-w-3xl text-[var(--text-heading-lg)] font-semibold leading-[var(--leading-heading-lg)] tracking-[var(--tracking-heading-lg)] text-[var(--color-graphite-black)]">
            Pilih halaman kerja sesuai peran tim.
          </h1>
          <p className="mt-4 max-w-2xl text-[var(--text-body)] text-[var(--color-stone-gray)]">
            Supervisor melakukan upload dan analisis gambar daun, Agronomist melakukan pelabelan
            serta verifikasi hasil, sementara Manager memantau ritme operasional tim.
          </p>
        </section>

        <section className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          <Link
            href="/supervisor"
            className="group rounded-[var(--radius-card)] border border-[rgb(90_130_222_/_0.35)] bg-[rgb(90_130_222_/_0.08)] p-8 shadow-[var(--shadow-sm)] transition hover:shadow-[var(--shadow-md)]"
          >
            <span className="inline-flex rounded-full bg-[#324994] px-4 py-1 text-[var(--text-caption)] text-white">
              Supervisor
            </span>
            <h2 className="mt-4 text-[var(--text-subheading)] font-semibold tracking-[var(--tracking-subheading)]">
              Upload &amp; Analisis Daun
            </h2>
            <p className="mt-2 text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">
              Kirim foto daun tomat atau padi, lalu simpan hasil klasifikasi dan deteksi area penyakit
              secara otomatis.
            </p>
            <p className="mt-6 text-[var(--text-body-sm)] font-medium text-[#324994] group-hover:underline">
              Buka halaman Supervisor
            </p>
          </Link>

          <Link
            href="/agronomist"
            className="group rounded-[var(--radius-card)] border border-[rgb(208_72_65_/_0.35)] bg-[rgb(208_72_65_/_0.08)] p-8 shadow-[var(--shadow-sm)] transition hover:shadow-[var(--shadow-md)]"
          >
            <span className="inline-flex rounded-full bg-[var(--color-action-red)] px-4 py-1 text-[var(--text-caption)] text-white">
              Agronomist
            </span>
            <h2 className="mt-4 text-[var(--text-subheading)] font-semibold tracking-[var(--tracking-subheading)]">
              Labeling &amp; Verifikasi
            </h2>
            <p className="mt-2 text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">
              Tinjau hasil deteksi, tentukan label final tiap tanaman, dan simpan catatan
              evaluasi kualitas data training model.
            </p>
            <p className="mt-6 text-[var(--text-body-sm)] font-medium text-[var(--color-action-red)] group-hover:underline">
              Buka halaman Agronomist
            </p>
          </Link>

          <Link
            href="/manager"
            className="group rounded-[var(--radius-card)] border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] p-8 shadow-[var(--shadow-sm)] transition hover:shadow-[var(--shadow-md)]"
          >
            <span className="inline-flex rounded-full bg-[var(--color-surface-frost)] px-4 py-1 text-[var(--text-caption)] text-[var(--color-storm-gray)]">
              Manager
            </span>
            <h2 className="mt-4 text-[var(--text-subheading)] font-semibold tracking-[var(--tracking-subheading)]">
              Monitor Operasional
            </h2>
            <p className="mt-2 text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">
              Pantau alur kerja lintas role dan arahkan tindak lanjut operasional setelah proses
              analisis dan labeling selesai.
            </p>
            <p className="mt-6 text-[var(--text-body-sm)] font-medium text-[var(--color-graphite-black)] group-hover:underline">
              Buka halaman Manager
            </p>
          </Link>
        </section>
      </main>

      <footer className="border-t border-[var(--color-cloud-mist)]">
        <div className="mx-auto w-full max-w-6xl px-6 py-4">
          <p className="text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
            Didukung MobileNetV2 · PlantVillage (Tomat) · Rice Leaf Diseases (Padi)
          </p>
        </div>
      </footer>
    </div>
  );
}
