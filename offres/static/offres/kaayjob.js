/* Kaay Job — scripts du site (un seul fichier) */
document.documentElement.classList.add("js");

document.addEventListener("DOMContentLoaded", () => {

    const regionSelect = document.querySelector("[data-region-select]");
    const communeInput = document.querySelector("[data-commune-input]");
    const communesList = document.getElementById("communes-suggestions");
    const localitesData = document.getElementById("localites-par-region");
    if (regionSelect && communeInput && communesList && localitesData) {
        const localitesParRegion = JSON.parse(localitesData.textContent);
        const updateLocalites = () => {
            communesList.replaceChildren();
            (localitesParRegion[regionSelect.value] || []).forEach((localite) => {
                const option = document.createElement("option");
                option.value = localite;
                communesList.append(option);
            });
        };
        regionSelect.addEventListener("change", updateLocalites);
        updateLocalites();
    }

    /* Menu mobile */
    const burger = document.querySelector("[data-burger]");
    const menu = document.getElementById("menu");
    if (burger && menu) {
        burger.addEventListener("click", () => {
            const ouvert = menu.classList.toggle("is-open");
            burger.setAttribute("aria-expanded", String(ouvert));
            burger.setAttribute("aria-label", ouvert ? "Fermer le menu" : "Ouvrir le menu");
        });
    }

    if (menu) {
        menu.addEventListener("click", (event) => {
            if (event.target.closest("a") && menu.classList.contains("is-open")) {
                menu.classList.remove("is-open");
                if (burger) burger.setAttribute("aria-expanded", "false");
            }
        });
    }

    const account = document.querySelector(".account");
    if (account) {
        const accountToggle = account.querySelector(".account-toggle");
        account.addEventListener("toggle", () => {
            accountToggle.setAttribute("aria-expanded", String(account.open));
        });
        document.addEventListener("click", (event) => {
            if (account.open && !account.contains(event.target)) account.open = false;
        });
        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape" && account.open) {
                account.open = false;
                accountToggle.focus();
            }
        });
    }

    document.querySelectorAll("[data-file-picker]").forEach((picker) => {
        const input = picker.querySelector('input[type="file"]');
        const clearButton = picker.querySelector("[data-clear-file]");
        const fileName = picker.querySelector("[data-file-name]");
        if (!input || !clearButton || !fileName) return;

        const updateSelection = () => {
            const file = input.files && input.files[0];
            fileName.textContent = file ? file.name : "";
            clearButton.hidden = !file;
        };

        input.addEventListener("change", updateSelection);
        clearButton.addEventListener("click", () => {
            input.value = "";
            updateSelection();
            input.focus();
        });
    });

    /* Retour en haut de page (bouton flottant et lien du pied de page) */
    const calme = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const boutonsHaut = document.querySelectorAll("[data-top]");
    boutonsHaut.forEach((haut) => haut.addEventListener("click", (event) => {
        event.preventDefault();
        window.scrollTo({ top: 0, behavior: calme ? "auto" : "smooth" });
    }));
    const flottant = document.querySelector(".scroll-top");

    /* En-tête resserré et bouton flottant au défilement */
    const surDefilement = () => {
        document.body.classList.toggle("is-scrolled", window.scrollY > 40);
        if (flottant) flottant.classList.toggle("is-on", window.scrollY > 600);
    };
    window.addEventListener("scroll", surDefilement, { passive: true });
    surDefilement();

    /* Apparition progressive des blocs */
    const blocs = document.querySelectorAll(".reveal");
    if ("IntersectionObserver" in window && !calme) {
        const observateur = new IntersectionObserver((entrees) => {
            entrees.forEach((entree) => {
                if (entree.isIntersecting) {
                    entree.target.classList.add("is-visible");
                    observateur.unobserve(entree.target);
                }
            });
        }, { threshold: 0.1, rootMargin: "0px 0px -40px 0px" });
        blocs.forEach((bloc) => observateur.observe(bloc));
    } else {
        blocs.forEach((bloc) => bloc.classList.add("is-visible"));
    }

    /* Chiffres qui comptent jusqu'à leur valeur : <strong data-count> */
    document.querySelectorAll("[data-count]").forEach((element) => {
        const cible = parseInt(element.textContent, 10);
        if (!Number.isFinite(cible) || cible < 1 || calme) return;
        const debut = performance.now();
        const pas = (instant) => {
            const p = Math.min((instant - debut) / 1000, 1);
            element.textContent = Math.round(cible * (1 - Math.pow(1 - p, 3)));
            if (p < 1) requestAnimationFrame(pas);
        };
        element.textContent = "0";
        requestAnimationFrame(pas);
    });

    /* Menu : la section visible est mise en surbrillance */
    const liens = [...document.querySelectorAll("[data-spy]")];
    const sections = liens
        .map((lien) => document.getElementById(lien.dataset.spy))
        .filter((section, index, tout) => section && tout.indexOf(section) === index);
    if (sections.length && "IntersectionObserver" in window) {
        const actif = (id) => liens.forEach((lien) => {
            const oui = lien.dataset.spy === id;
            lien.classList.toggle("is-active", oui);
            if (oui) lien.setAttribute("aria-current", "true"); else lien.removeAttribute("aria-current");
        });
        const espion = new IntersectionObserver((entrees) => {
            entrees.forEach((entree) => { if (entree.isIntersecting) actif(entree.target.id); });
        }, { rootMargin: "-45% 0px -50% 0px" });
        sections.forEach((section) => espion.observe(section));
    }

    /* Afficher / masquer un mot de passe */
    document.addEventListener("click", (event) => {
        const bouton = event.target.closest("[data-toggle-password]");
        if (!bouton) return;
        const champ = bouton.parentElement.querySelector("input");
        if (!champ) return;
        const visible = champ.type === "password";
        champ.type = visible ? "text" : "password";
        const libelle = visible ? "Masquer le mot de passe" : "Afficher le mot de passe";
        const symbole = bouton.querySelector("use");
        if (symbole) symbole.setAttribute("href", visible ? "#i-eye-off" : "#i-eye");
        bouton.setAttribute("aria-pressed", String(visible));
        bouton.setAttribute("aria-label", libelle);
        bouton.setAttribute("title", libelle);
    });

    /* Confirmation avant une action sensible : <form data-confirm="..."> */
    document.addEventListener("submit", (event) => {
        const message = event.target.getAttribute("data-confirm");
        if (message && !window.confirm(message)) event.preventDefault();
    });

    /* Copier un texte : <button data-copy="#id"> */
    document.addEventListener("click", (event) => {
        const bouton = event.target.closest("[data-copy]");
        if (!bouton) return;
        const source = document.querySelector(bouton.getAttribute("data-copy"));
        if (source && navigator.clipboard) {
            navigator.clipboard.writeText(source.textContent.trim());
            bouton.textContent = "Copié";
        }
    });

    /* Notifications : fermeture automatique après 5 secondes */
    document.querySelectorAll("[data-notification]").forEach((notification) => {
        let minuteur;
        const fermer = () => {
            notification.classList.add("is-dismissing");
            window.setTimeout(() => notification.remove(), 250);
        };
        const demarrer = () => {
            window.clearTimeout(minuteur);
            minuteur = window.setTimeout(fermer, 5000);
        };
        notification.querySelector("[data-notification-close]").addEventListener("click", fermer);
        notification.addEventListener("mouseenter", () => window.clearTimeout(minuteur));
        notification.addEventListener("mouseleave", demarrer);
        notification.addEventListener("focusin", () => window.clearTimeout(minuteur));
        notification.addEventListener("focusout", demarrer);
        demarrer();
    });
});
