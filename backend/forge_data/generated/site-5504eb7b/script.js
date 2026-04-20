// JavaScript é opcional para uma landing page estática simples,
// mas pode ser usado para funcionalidades como:
// - Animações de scroll (ex: elementos que aparecem ao rolar)
// - Galeria de imagens
// - Formulário de contato (com backend)

// Para este pedido, que foca em uma landing page estática e "simples",
// vamos manter o JS mínimo, ou seja, nenhum, pois o CSS já lida com transições
// e a página é funcional sem ele.

// Se houvesse necessidade de um menu hamburger para mobile, ou um carrossel,
// o JS seria implementado aqui.

// Exemplo de JS para um possível efeito de fade-in ao rolar (descomentar se quiser usar)
/*
document.addEventListener("DOMContentLoaded", function() {
    const sections = document.querySelectorAll("section");

    const observerOptions = {
        root: null,
        rootMargin: "0px",
        threshold: 0.1 // Quantidade de visibilidade para acionar o callback
    };

    const observer = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add("fade-in");
                observer.unobserve(entry.target); // Para o elemento aparecer apenas uma vez
            }
        });
    }, observerOptions);

    sections.forEach(section => {
        section.classList.add("fade-on-scroll"); // Adiciona classe base para JS
        observer.observe(section);
    });
});
*/

// Adicionar no CSS (se usar o JS acima):
/*
.fade-on-scroll {
    opacity: 0;
    transform: translateY(20px);
    transition: opacity 0.6s ease-out, transform 0.6s ease-out;
}

.fade-on-scroll.fade-in {
    opacity: 1;
    transform: translateY(0);
}
*/