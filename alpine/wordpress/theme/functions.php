<?php
defined('ABSPATH') || exit;
add_action('after_setup_theme', function () {
    foreach (array('title-tag', 'post-thumbnails', 'align-wide', 'responsive-embeds', 'woocommerce', 'editor-styles') as $feature) add_theme_support($feature);
    add_editor_style('alpine.css');
    register_nav_menu('primary', 'Primary navigation');
});
add_action('wp_enqueue_scripts', function () {
    wp_enqueue_style('alpine-field', get_theme_file_uri('alpine.css'), array(), '1.0');
    wp_enqueue_script('alpine-events', get_theme_file_uri('events.js'), array(), '1.0', true);
});
add_filter('excerpt_length', function () { return 24; });
add_action('wp_head', function () {
    if (is_singular()) echo '<meta name="description" content="' . esc_attr(wp_trim_words(wp_strip_all_tags(strip_shortcodes(get_post_field('post_content', get_queried_object_id()))), 28)) . '">';
});
function alpine_nav() {
    foreach (array('about'=>'About','journal'=>'Journal','membership'=>'Membership','adventures'=>'Adventures','contact'=>'Contact') as $slug=>$label) {
        $page=get_page_by_path($slug);
        if ($page) echo '<a href="'.esc_url(get_permalink($page)).'">'.esc_html($label).'</a>';
    }
}
