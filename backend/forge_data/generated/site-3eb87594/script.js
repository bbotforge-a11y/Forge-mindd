// Adiciona rolagem suave para links de âncora
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault(); // Previne o comportamento padrão do link

        // Rola até o elemento referenciado pelo href de forma suave
        document.querySelector(this.getAttribute('href')).scrollIntoView({
            behavior: 'smooth'
        });
    });
});

// Para uma landing page estática, o formulário de contato geralmente
// não tem um processamento JavaScript complexo no cliente.
// A ação padrão do formulário (`action="#" method="POST"`) faria a página recarregar.
// Em um cenário real, você apontaria `action` para um serviço de backend
// (ex: Formspree, Netlify Forms) ou um script PHP/Node.js para lidar com o envio.
// Não é necessário JS adicional para a funcionalidade básica estática.